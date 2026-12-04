# ruff: noqa: F811 (shared fixtures imported from test_checkin)
"""Recovery regression checks with synthetic data and no external providers.

Recreating a Background object tests recovery from persisted state; it is not a real process
restart or a measurement of production scheduling delay.
"""

import logging
from datetime import datetime, timedelta

import pytest
import sentry_sdk
from sentry_sdk.transport import Transport
from sqlalchemy import event, func, select
from sqlalchemy.exc import OperationalError
from test_checkin import NOW, client, engine, inbox, make_team, raise_now, signed_in  # noqa: F401

from app import background, observability
from app.config import Settings
from app.db.models import CheckinAlert, CheckinEvent, CheckinMark, TeamNote
from app.db.session import session_scope
from app.email import Email, MailError
from app.teams import checkin


class MailSink:
    def __init__(self):
        self.sent: list[Email] = []

    def send(self, message: Email) -> None:
        self.sent.append(message)


def test_storage_failure_rolls_back_a_note_and_allows_a_safe_retry(engine, client):
    team_id = make_team(engine)
    headers = signed_in(client, engine, "boss@example.com")
    body = {"category": "launch", "startsOn": NOW.date().isoformat(), "memo": "Synthetic release"}

    def fail_insert(_connection, _cursor, statement, _parameters, _context, _many):
        if statement.lstrip().upper().startswith("INSERT INTO TEAM_NOTES"):
            raise OperationalError("synthetic database outage", {}, RuntimeError("QA canary"))

    event.listen(engine, "before_cursor_execute", fail_insert)
    try:
        failed = client.post(f"/teams/{team_id}/notes", headers=headers, json=body)
    finally:
        event.remove(engine, "before_cursor_execute", fail_insert)

    assert failed.status_code == 503
    assert failed.json()["error"]["code"] == "storage_unavailable"
    assert "QA canary" not in failed.text
    with session_scope(engine) as db:
        assert db.scalar(select(func.count()).select_from(TeamNote)) == 0

    assert client.post(f"/teams/{team_id}/notes", headers=headers, json=body).status_code == 201
    with session_scope(engine) as db:
        assert db.scalar(select(func.count()).select_from(TeamNote)) == 1


def test_due_checkin_recovers_with_a_new_worker_without_early_or_duplicate_send(
    engine, monkeypatch
):
    team_id = make_team(engine)
    assert raise_now(engine, team_id) == 1
    clock = [NOW + timedelta(hours=1) - timedelta(seconds=1)]
    mail = MailSink()

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0] if tz else clock[0].replace(tzinfo=None)

    monkeypatch.setattr(background, "datetime", Clock)
    monkeypatch.setattr(background, "session_scope", lambda: session_scope(engine))
    monkeypatch.setattr(background, "_mailer", lambda: mail)
    worker = background.Background()
    worker._checkins()
    assert not inbox(engine, "boss@example.com") and not mail.sent

    def unavailable(*_args):
        raise OperationalError("synthetic outage", {}, RuntimeError("QA database unavailable"))

    clock[0] = NOW + timedelta(hours=1)
    monkeypatch.setattr(background, "run_checkins", unavailable)
    worker._checkins()  # a failed pass is contained; persisted work must remain due
    with session_scope(engine) as db:
        waiting = db.scalar(select(CheckinAlert))
        original_due = waiting.send_after
        assert waiting.status == "waiting" and waiting.sent_at is None
        assert db.scalar(select(func.count()).select_from(CheckinMark)) == 0

    worker.stop()
    engine.dispose()
    monkeypatch.setattr(background, "run_checkins", checkin.run_due)
    clock[0] += timedelta(seconds=30)
    resumed = background.Background()
    resumed._checkins()
    resumed._checkins()
    with session_scope(engine) as db:
        alert = db.scalar(select(CheckinAlert))
        assert alert.status == "sent" and alert.send_after == original_due
        # checkin-v4: HR is the only recipient (was HR and the supervisor)
        assert db.scalar(select(func.count()).select_from(CheckinMark)) == 1
        assert (
            db.scalar(
                select(func.count()).select_from(CheckinEvent).where(CheckinEvent.event == "sent")
            )
            == 1
        )
    assert len(mail.sent) == 1
    assert len(inbox(engine, "boss@example.com")) == 0
    assert len(inbox(engine, "hr@example.com")) == 1


@pytest.mark.parametrize("accepted_before_timeout", [False, True])
def test_mail_failure_preserves_checkin_state_without_blind_resend(engine, accepted_before_timeout):
    team_id = make_team(engine)
    assert raise_now(engine, team_id) == 1
    attempts: list[Email] = []
    accepted: list[Email] = []

    class UncertainMailer:
        def send(self, message: Email) -> None:
            attempts.append(message)
            if accepted_before_timeout:
                accepted.append(message)
            raise MailError("Synthetic provider timeout")

    due = NOW + timedelta(hours=1)
    sessions = lambda: session_scope(engine)  # noqa: E731
    assert checkin.run_due(sessions, due, UncertainMailer())["sent"] == 1
    assert not checkin.run_due(sessions, due + timedelta(minutes=1), UncertainMailer())
    assert len(attempts) == 1  # checkin-v4: HR is the only recipient
    assert len(accepted) == (1 if accepted_before_timeout else 0)
    assert len(inbox(engine, "hr@example.com")) == 1
    assert len(inbox(engine, "boss@example.com")) == 0
    with session_scope(engine) as db:
        assert db.scalar(select(CheckinAlert)).status == "sent"
        assert db.scalar(select(func.count()).select_from(CheckinMark)) == 1


def test_failing_telemetry_transport_does_not_break_the_api_response(client):
    attempts = []
    original_client = sentry_sdk.get_global_scope().client

    class OfflineTransport(Transport):
        offline = True

        def capture_envelope(self, envelope):
            attempts.append(envelope)
            if self.offline:
                raise RuntimeError("Synthetic telemetry outage")

    config = Settings(sentry_dsn="https://public@sentry.example.invalid/1", _env_file=None)
    transport = OfflineTransport()
    observability.init_sentry(config, transport)

    @client.app.get("/qa/telemetry-control")
    def logged_control():
        logging.getLogger("app.qa").error("Synthetic QA fault")
        return {"ok": True}

    try:
        result = client.get("/qa/telemetry-control")
        assert result.status_code == 200 and result.json() == {"ok": True}
        assert attempts
    finally:
        transport.offline = False  # remove the fault before the SDK's own shutdown flush
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(original_client)

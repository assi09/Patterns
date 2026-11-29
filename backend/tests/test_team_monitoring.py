"""Monitoring the team product: the Monday job's reports for the week now due, check-in alerts and
consents in /metrics, and the weekly job's failures in Sentry. Made-up people and teams."""

import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import sentry_sdk
from alembic import command
from alembic.config import Config
from prometheus_client import CollectorRegistry, generate_latest
from prometheus_client.registry import Collector
from sqlalchemy import create_engine, select

from app import observability
from app.agent.llm import ScriptedLLM
from app.api import prometheus
from app.config import Settings
from app.db.daily import save_daily
from app.db.models import CheckinAlert, Team, TeamMembership, TeamReport, User
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import checkin, memberships, reports
from app.teams.briefing import brief

NOW = datetime(2026, 10, 26, 9, tzinfo=UTC)  # a Monday, three hours after the 06:00 run
TODAY = NOW.date()
WEEK = reports.last_full_week(TODAY)  # 2026-10-19 to 25
CREATED = NOW - timedelta(days=60)
LATE = (Step("sleep_minutes", TODAY - timedelta(days=22), -75.0),)


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


def make_team(engine, name: str, size: int, created=CREATED) -> uuid.UUID:
    start = TODAY - timedelta(days=90)
    with session_scope(engine) as db:
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        if boss is None:
            boss = User(email="boss@example.com", status="approved", role="supervisor")
            db.add(boss)
            db.flush()
        team = memberships.create_team(db, boss, name, None, created)
        for i in range(size):
            person = User(email=f"{name.lower()}{i:02d}@example.com", status="approved")
            db.add(person)
            db.flush()
            save_daily(db, person.id, "google_health", generate(start, 89, LATE, seed=i).frame)
            memberships.join(db, team, person, created)
        return team.id


def make_report(engine, team_id, briefed=False, emailed=True) -> str:
    with session_scope(engine) as db:
        team = db.get(Team, team_id)
        report = reports.build_report(db, team, WEEK, NOW)
        if briefed:
            brief(ScriptedLLM([]), db, team, report, TODAY, NOW, 0.1)
        if emailed:
            report.emailed_at = NOW
        return report.status


def exposition(engine, now=NOW) -> str:
    class Families(Collector):
        def collect(self):
            with session_scope(engine) as db:
                yield from prometheus._weekly(db, now) + prometheus._checkins(db, now)

    registry = CollectorRegistry()
    registry.register(Families())
    return generate_latest(registry).decode()


def value(text: str, name: str) -> float:
    (line,) = [line for line in text.splitlines() if line.startswith(name + " ")]
    return float(line.split()[1])


@pytest.mark.parametrize(
    ("now", "week_start"),
    [
        (datetime(2026, 10, 26, 6, 59, tzinfo=UTC), "2026-10-12"),  # the run may still be going
        (datetime(2026, 10, 26, 7, 0, tzinfo=UTC), "2026-10-19"),  # an hour after the run: due
        (datetime(2026, 10, 28, 12, tzinfo=UTC), "2026-10-19"),
        (datetime(2026, 11, 1, 23, tzinfo=UTC), "2026-10-19"),  # Sunday: next week not over
    ],
)
def test_a_week_is_due_an_hour_after_its_monday_run(now, week_start):
    week, run_at = prometheus.due_week(now)
    assert week.start.isoformat() == week_start
    assert run_at == datetime.combine(week.end + timedelta(days=1), prometheus.WEEKLY_RUN, UTC)


def test_a_failed_run_is_told_apart_from_one_that_withheld_reports(engine):
    ready = make_team(engine, "Design", 7)
    small = make_team(engine, "Small", 3)
    make_team(engine, "Forgotten", 7)  # existed at the run, but the run never reached it
    make_team(engine, "Newer", 7, created=NOW)  # made after the run: not due yet
    assert make_report(engine, ready, briefed=True) == "ready"
    assert make_report(engine, small, emailed=False) == "withheld"

    text = exposition(engine)
    assert 'patterns_weekly_reports{status="ready"} 1.0' in text
    assert 'patterns_weekly_reports{status="withheld"} 1.0' in text
    assert 'patterns_weekly_reports{status="missing"} 1.0' in text
    assert 'patterns_weekly_reports{status="paused"} 0.0' in text
    assert "patterns_weekly_reports_not_emailed 1.0" in text
    assert "patterns_weekly_briefings 1.0" in text
    week_start = datetime(2026, 10, 19, tzinfo=UTC).timestamp()
    assert value(text, "patterns_weekly_week_start_timestamp_seconds") == week_start
    assert value(text, "patterns_weekly_report_last_made_timestamp_seconds") > week_start
    for secret in ("Design", "Small", "Forgotten", "boss@", "example.com"):
        assert secret not in text


def test_a_successful_run_that_withheld_every_report_is_not_missing(engine):
    for name in ("Alpha", "Beta"):
        assert make_report(engine, make_team(engine, name, 2)) == "withheld"
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="withheld"} 2.0' in text
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    assert "patterns_weekly_reports_not_emailed 0.0" in text


def test_a_paused_team_has_no_report_by_design_and_is_not_missing(engine, monkeypatch):
    paused = make_team(engine, "Squad", 7)
    monkeypatch.setattr(
        prometheus, "overlap_problem", lambda db, team: "too alike" if team.id == paused else None
    )
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="paused"} 1.0' in text
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text


def test_before_any_run_nothing_is_missing_and_nothing_was_made(engine):
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    assert value(text, "patterns_weekly_report_last_made_timestamp_seconds") == 0


def test_checkin_alerts_by_status_overdue_and_consents_by_rule(engine):
    team_id = make_team(engine, "Design", 7)
    with session_scope(engine) as db:
        rows = list(db.scalars(select(TeamMembership).where(TeamMembership.team_id == team_id)))
        versions = (checkin.CONSENT_VERSION, checkin.CONSENT_VERSION, "checkin-v1")
        for row, version in zip(rows[:3], versions, strict=True):
            row.checkin_alerts = True
            row.checkin_consent_version = version
        rows[3].checkin_consent_version = checkin.CONSENT_VERSION  # switched off: not counted
        rows[4].checkin_alerts = True
        rows[4].checkin_consent_version = checkin.CONSENT_VERSION
        rows[4].left_at = NOW  # left the team: not counted
        for i, (status, due) in enumerate(
            (
                ("waiting", NOW - timedelta(minutes=30)),  # overdue: the pass is not sending
                ("waiting", NOW + timedelta(minutes=30)),  # still within its hour
                ("sent", NOW - timedelta(days=3)),
                ("withdrawn", NOW - timedelta(days=5)),
            )
        ):
            db.add(
                CheckinAlert(
                    team_id=team_id,
                    user_id=rows[i].user_id,
                    rule=checkin.RULE,
                    last_day=TODAY,
                    evidence=[],
                    status=status,
                    raised_at=due - timedelta(hours=1),
                    send_after=due,
                )
            )
    text = exposition(engine)
    assert 'patterns_checkin_alerts{status="waiting"} 2.0' in text
    assert 'patterns_checkin_alerts{status="sent"} 1.0' in text
    assert 'patterns_checkin_alerts{status="withdrawn"} 1.0' in text
    assert "patterns_checkin_alerts_overdue 1.0" in text
    assert 'patterns_checkin_consents{state="current"} 2.0' in text
    assert 'patterns_checkin_consents{state="paused"} 1.0' in text
    assert "patterns_check_ins" not in text  # the morning questionnaire is a different thing


def test_the_new_numbers_reach_the_metrics_endpoint(engine, monkeypatch):
    from fastapi.testclient import TestClient
    from pydantic import SecretStr

    from app.api.main import create_app
    from app.config import settings

    monkeypatch.setattr(settings, "metrics_token", SecretStr("made-up-token"))
    app = create_app()
    prometheus._collector.sessions = lambda: session_scope(engine)
    prometheus._collector._last = None
    text = TestClient(app).get("/metrics", headers={"Authorization": "Bearer made-up-token"}).text
    for name in (
        "patterns_weekly_reports",
        "patterns_weekly_reports_not_emailed",
        "patterns_weekly_briefings",
        "patterns_weekly_report_last_made_timestamp_seconds",
        "patterns_weekly_week_start_timestamp_seconds",
        "patterns_checkin_alerts",
        "patterns_checkin_alerts_overdue",
        "patterns_checkin_consents",
    ):
        assert f"# TYPE {name} gauge" in text
    assert "patterns_database_up 1.0" in text


class Kept(sentry_sdk.transport.Transport):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[dict] = []

    def capture_envelope(self, envelope) -> None:
        self.events += [item.payload.json for item in envelope.items if item.type == "event"]


def test_the_weekly_job_reports_a_failed_briefing_to_sentry_without_the_team(
    engine, monkeypatch, tmp_path, caplog, capsys
):
    import app.teams.__main__ as cli

    make_team(engine, "Confidential Squad", 7)
    kept = Kept()
    started = []

    def start(settings):
        started.append(True)
        return observability.init_sentry(
            Settings(sentry_dsn="https://public@sentry.example.invalid/1", _env_file=None),
            transport=kept,
        )

    def broken(*args, **kwargs):
        raise RuntimeError("made-up briefing outage")

    monkeypatch.setattr(cli.logger, "disabled", False)  # Alembic's fileConfig turns it off
    monkeypatch.setattr(cli, "init_sentry", start)
    monkeypatch.setattr(cli, "brief", broken)
    monkeypatch.setattr(cli, "session_scope", lambda: session_scope(engine))
    monkeypatch.setattr(cli.settings, "data_dir", tmp_path)
    monkeypatch.setattr(cli.settings, "email_backend", "outbox")
    monkeypatch.setattr(cli.OpenAILLM, "from_settings", lambda *a, **k: ScriptedLLM([]))
    try:
        with caplog.at_level(logging.ERROR, logger="app.teams.weekly"):
            assert cli.main(["weekly", "--week", WEEK.start.isoformat(), "--agent"]) == 0
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)  # off again: init() stays active
    assert started == [True]
    (record,) = [r for r in caplog.records if r.name == "app.teams.weekly"]
    assert record.getMessage() == "Weekly job: a team's briefing failed (RuntimeError)"
    (event,) = kept.events
    assert "Confidential Squad" not in str(event)
    (raised,) = event["exception"]["values"]
    assert raised["type"] == "RuntimeError" and "made-up" not in raised.get("value", "")
    err = capsys.readouterr().err
    assert "Confidential Squad: no briefing (RuntimeError)" in err  # as the job printed before
    assert "Traceback" not in err and "made-up briefing outage" not in err
    with session_scope(engine) as db:  # the report and its email still went out
        (report,) = db.scalars(select(TeamReport))
        assert report.status == "ready" and report.emailed_at is not None

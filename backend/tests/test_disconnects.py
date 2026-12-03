"""The supervisor hears how many members stopped syncing, once per stretch, and never who."""

from datetime import UTC, date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select

from app.db.models import (
    DemoAccount,
    DemoTeam,
    Notification,
    SyncRun,
    Team,
    TeamMembership,
    User,
)
from app.db.session import session_scope
from app.email import Email, MailError
from app.teams import alerts, disconnects, memberships

NOW = datetime(2026, 12, 4, 9, tzinfo=UTC)
JOINED = NOW - timedelta(days=30)


class Mail:
    def __init__(self, fails: bool = False) -> None:
        self.sent: list[Email] = []
        self.fails = fails

    def send(self, email: Email) -> None:
        if self.fails:
            raise MailError("down")
        self.sent.append(email)


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


@pytest.fixture
def team_id(engine):
    with session_scope(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        db.add(boss)
        db.flush()
        return memberships.create_team(db, boss, "Design", None, JOINED).id


def member(engine, team_id, name: str, synced_days_ago: float | None, joined=JOINED) -> str:
    """A member who joined at `joined` and last synced that many days before NOW (None: never)."""
    with session_scope(engine) as db:
        user = User(email=f"{name}@member.test", status="approved")
        db.add(user)
        db.flush()
        memberships.join(db, db.get(Team, team_id), user, joined)
        if synced_days_ago is not None:
            done = NOW - timedelta(days=synced_days_ago)
            db.add(
                SyncRun(
                    user_id=user.id,
                    source="google_health",
                    status="succeeded",
                    range_start=date(2026, 11, 1),
                    range_end=date(2026, 11, 2),
                    started_at=done,
                    finished_at=done,
                )
            )
        return str(user.id)


def sync(engine, user_id: str, at: datetime, status="succeeded", source="google_health"):
    import uuid

    with session_scope(engine) as db:
        db.add(
            SyncRun(
                user_id=uuid.UUID(user_id),
                source=source,
                status=status,
                range_start=date(2026, 11, 1),
                range_end=date(2026, 11, 2),
                started_at=at,
                finished_at=at,
            )
        )


def notify(engine, team_id, now=NOW, mail=None) -> tuple[int, Mail]:
    mail = mail or Mail()
    with session_scope(engine) as db:
        found = disconnects.notify(db, db.get(Team, team_id), now, mail, "https://app.example")
    return found, mail


def inbox(engine) -> list[Notification]:
    with session_scope(engine) as db:
        rows = db.scalars(select(Notification).where(Notification.kind == "team_sync")).all()
        db.expunge_all()
        return list(rows)


def test_a_member_silent_for_three_days_is_counted_without_a_name(engine, team_id):
    member(engine, team_id, "ana", synced_days_ago=0.5)
    member(engine, team_id, "bo", synced_days_ago=4)
    member(engine, team_id, "cy", synced_days_ago=10)
    found, mail = notify(engine, team_id)
    assert found == 2
    [email] = mail.sent
    assert email.to == "boss@example.com"
    assert email.subject == "Design: 2 members not syncing"
    assert "2 members of Design have not synced" in email.text
    [message] = inbox(engine)
    assert message.title == "Design: 2 members not syncing" and message.link == "/settings"
    for text in (email.subject, email.text, email.html, message.title, message.body):
        for name in ("ana", "bo", "cy", "member.test"):
            assert name not in text


def test_each_member_is_counted_once_per_stretch_without_data(engine, team_id):
    bo = member(engine, team_id, "bo", synced_days_ago=4)
    assert notify(engine, team_id)[0] == 1
    # The next days: still silent, nothing new to say.
    assert notify(engine, team_id, NOW + timedelta(days=1))[0] == 0
    assert notify(engine, team_id, NOW + timedelta(days=2))[0] == 0
    assert len(inbox(engine)) == 1
    # They sync again, then go quiet: a new stretch, counted again.
    sync(engine, bo, NOW + timedelta(days=3))
    assert notify(engine, team_id, NOW + timedelta(days=4))[0] == 0
    assert notify(engine, team_id, NOW + timedelta(days=6, hours=1))[0] == 1
    assert len(inbox(engine)) == 2


def test_the_count_includes_earlier_ones_when_someone_new_stops(engine, team_id):
    member(engine, team_id, "bo", synced_days_ago=5)
    notify(engine, team_id)
    member(engine, team_id, "cy", synced_days_ago=2)
    found, mail = notify(engine, team_id, NOW + timedelta(days=1, hours=1))
    assert found == 1
    assert mail.sent[0].subject == "Design: 2 members not syncing"


def test_one_member_reads_in_the_singular(engine, team_id):
    member(engine, team_id, "bo", synced_days_ago=4)
    _, mail = notify(engine, team_id)
    assert mail.sent[0].subject == "Design: 1 member not syncing"
    assert "1 member of Design has not synced" in mail.sent[0].text


def test_a_new_member_has_three_days_to_sync_first(engine, team_id):
    member(engine, team_id, "new", synced_days_ago=None, joined=NOW - timedelta(days=2))
    assert notify(engine, team_id)[0] == 0
    assert notify(engine, team_id, NOW + timedelta(days=1, hours=1))[0] == 1


def test_failed_syncs_and_calendar_syncs_do_not_count_as_data(engine, team_id):
    bo = member(engine, team_id, "bo", synced_days_ago=5)
    sync(engine, bo, NOW - timedelta(hours=1), status="failed")  # an expired Google sign-in
    sync(engine, bo, NOW - timedelta(hours=1), source="google_calendar")
    assert notify(engine, team_id)[0] == 1


def test_people_who_left_and_made_up_demo_members_are_not_counted(engine, team_id):
    gone = member(engine, team_id, "gone", synced_days_ago=9)
    demo = member(engine, team_id, "demo", synced_days_ago=None)
    with session_scope(engine) as db:
        import uuid

        db.execute(
            TeamMembership.__table__.update()
            .where(TeamMembership.user_id == uuid.UUID(gone))
            .values(left_at=NOW - timedelta(days=1))
        )
        db.add(DemoTeam(team_id=team_id, created_at=JOINED))
        db.flush()
        db.add(DemoAccount(user_id=uuid.UUID(demo), team_id=team_id))
    found, mail = notify(engine, team_id)
    assert found == 0 and mail.sent == [] and inbox(engine) == []


def test_a_mail_failure_keeps_the_message_in_the_inbox(engine, team_id):
    member(engine, team_id, "bo", synced_days_ago=4)
    found, _ = notify(engine, team_id, mail=Mail(fails=True))
    assert found == 1 and len(inbox(engine)) == 1


def test_the_daily_pass_sends_it_and_one_failure_stops_no_alert(engine, team_id, monkeypatch):
    member(engine, team_id, "bo", synced_days_ago=4)
    monkeypatch.setattr(alerts, "_last_run", None)
    monkeypatch.setattr(alerts, "check_team", lambda *a, **k: [])
    counts = alerts.run_due(lambda: session_scope(engine), NOW, Mail(), "https://app.example")
    assert counts["disconnected"] == 1

    def broken(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(alerts, "_last_run", None)
    monkeypatch.setattr(disconnects, "notify", broken)
    raised = []
    monkeypatch.setattr(alerts, "check_team", lambda *a, **k: raised.append(1) or [])
    counts = alerts.run_due(
        lambda: session_scope(engine), NOW + timedelta(days=1), Mail(), "https://app.example"
    )
    assert counts["errors"] == 1 and raised == [1]


def test_with_its_email_off_the_count_still_reaches_the_inbox(engine, team_id):
    member(engine, team_id, "bo", synced_days_ago=4)
    with session_scope(engine) as db:
        db.get(Team, team_id).email_disconnects = False
    mail = Mail()
    found, _ = notify(engine, team_id, mail=mail)
    assert found == 1 and len(inbox(engine)) == 1 and mail.sent == []

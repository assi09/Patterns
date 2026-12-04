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
from app.agent.llm import LLMError, ScriptedLLM
from app.api import prometheus
from app.config import Settings
from app.db.daily import save_daily
from app.db.models import CheckinAlert, DemoTeam, Team, TeamMembership, TeamReport, User, WeeklyRun
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import checkin, memberships, reports
from app.teams.briefing import brief
from app.teams.email import MailError

NOW = datetime(2026, 10, 26, 9, tzinfo=UTC)  # a Monday, three hours after the 06:00 run
TODAY = NOW.date()
WEEK = reports.last_full_week(TODAY)  # 2026-10-19 to 25
CREATED = NOW - timedelta(days=60)
LATE = (Step("sleep_minutes", TODAY - timedelta(days=22), -75.0),)
# Kept far from any raise, so a stack's source lines can never show them by accident.
SECRET_TEAM = "Confidential Squad"
SECRET_ERROR = "made-up failure for Confidential Squad at boss@example.com"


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


def job(engine, monkeypatch, tmp_path, *argv, at=NOW, mail=True) -> int:
    """Run the real weekly command against the test database at `at`, emails to the outbox."""
    import app.teams.__main__ as cli

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return at

    monkeypatch.setattr(cli, "datetime", Clock)
    monkeypatch.setattr(cli, "init_sentry", lambda settings: False)
    monkeypatch.setattr(cli, "session_scope", lambda: session_scope(engine))
    monkeypatch.setattr(cli.settings, "data_dir", tmp_path)
    monkeypatch.setattr(cli.settings, "email_backend", "outbox")
    return cli.main(["weekly", *argv] + ([] if mail else ["--no-email"]))


def run_state(text: str) -> str:
    (state,) = [
        line.split('"')[1]
        for line in text.splitlines()
        if line.startswith("patterns_weekly_scheduled_run{") and line.endswith(" 1.0")
    ]
    return state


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
    assert "patterns_weekly_reports_not_briefed 0.0" in text  # the withheld one needs none
    week_start = datetime(2026, 10, 19, tzinfo=UTC).timestamp()
    assert value(text, "patterns_weekly_week_start_timestamp_seconds") == week_start
    assert value(text, "patterns_weekly_report_last_made_timestamp_seconds") > week_start
    for secret in ("Design", "Small", "Forgotten", "boss@", "example.com"):
        assert secret not in text


def test_a_demo_teams_report_built_without_email_is_not_an_unsent_email(engine):
    real = make_team(engine, "Design", 7)
    demo = make_team(engine, "Showcase", 7)
    with session_scope(engine) as db:
        db.add(DemoTeam(team_id=demo))
    make_report(engine, real, emailed=False)
    make_report(engine, demo, emailed=False)  # as `weekly --no-email` builds a demo's weeks

    text = exposition(engine)
    assert "patterns_weekly_reports_not_emailed 1.0" in text  # the real team's still counts
    assert 'patterns_weekly_reports{status="ready"} 2.0' in text  # both reports are still there
    assert "patterns_weekly_reports_not_briefed 2.0" in text  # neither was briefed


def test_a_scheduled_run_that_withheld_every_report_finished_and_nothing_is_missing(
    engine, monkeypatch, tmp_path
):
    for name in ("Alpha", "Beta"):
        make_team(engine, name, 2)
    assert job(engine, monkeypatch, tmp_path, "--scheduled", at=NOW.replace(hour=6, minute=1)) == 0
    text = exposition(engine)
    assert run_state(text) == "finished"
    assert value(text, "patterns_weekly_scheduled_run_finished_timestamp_seconds") > 0
    assert 'patterns_weekly_reports{status="withheld"} 2.0' in text
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    assert "patterns_weekly_reports_not_emailed 0.0" in text
    with session_scope(engine) as db:
        (run,) = db.scalars(select(WeeklyRun))
        assert (run.scheduled, run.every_team, run.week_start) == (True, True, WEEK.start)
        assert (run.withheld, run.ready, run.emailed, run.paused) == (2, 0, 2, [])


def test_reports_made_by_hand_do_not_stand_in_for_the_scheduled_run(engine, monkeypatch, tmp_path):
    make_team(engine, "Design", 7)
    # Before the 06:00 run, by hand: every report exists, but the cron has not run.
    assert job(engine, monkeypatch, tmp_path, at=NOW.replace(hour=1)) == 0
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="ready"} 1.0' in text
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    assert run_state(text) == "none"
    assert value(text, "patterns_weekly_scheduled_run_finished_timestamp_seconds") == 0
    assert value(text, "patterns_weekly_scheduled_run_armed") == 0  # no scheduled run yet
    # The cron then runs: its reports already exist, and now the run counts.
    assert job(engine, monkeypatch, tmp_path, "--scheduled", at=NOW.replace(hour=6)) == 0
    text = exposition(engine)
    assert run_state(text) == "finished"
    assert value(text, "patterns_weekly_scheduled_run_armed") == 1


def run_alert(engine, at: datetime) -> bool:
    """The "Weekly run not finished" rule's condition at `at`: armed, and the run not finished."""
    text = exposition(engine, now=at)
    return value(text, "patterns_weekly_scheduled_run_armed") == 1 and run_state(text) != "finished"


def test_the_first_scheduled_run_arms_only_its_own_week_and_a_missed_run_then_alerts(
    engine, monkeypatch, tmp_path
):
    make_team(engine, "Design", 7)
    first = NOW.replace(hour=6, minute=5)  # Monday 2026-10-26: the first run with --scheduled
    assert job(engine, monkeypatch, tmp_path, "--scheduled", at=first) == 0
    # Until 07:00 the previous week is still due, and it had no scheduled run: not a missed one.
    for at in (first, NOW.replace(hour=6, minute=20), NOW.replace(hour=6, minute=59)):
        assert not run_alert(engine, at), at
    # From 07:00 the first run's own week is due: armed, and the run finished.
    for at in (NOW.replace(hour=7), NOW.replace(hour=7, minute=15), NOW + timedelta(days=6)):
        assert not run_alert(engine, at), at
    # The following Monday's run never starts: quiet in its grace hour, then the condition
    # holds from 07:00, so Grafana's 15 minutes pending fire it at 07:15.
    monday = NOW + timedelta(days=7)
    assert not run_alert(engine, monday.replace(hour=6, minute=30))
    for at in (monday.replace(hour=7), monday.replace(hour=7, minute=15)):
        assert run_alert(engine, at), at


def test_a_scheduled_flag_before_the_run_time_is_not_the_scheduled_run(
    engine, monkeypatch, tmp_path
):
    make_team(engine, "Design", 7)
    assert job(engine, monkeypatch, tmp_path, "--scheduled", at=NOW.replace(hour=5)) == 0
    assert run_state(exposition(engine)) == "none"


def test_a_team_the_run_paused_stays_paused_after_the_overlap_clears(engine, monkeypatch, tmp_path):
    from app.teams import memberships as live_memberships
    from app.teams import reports as live_reports

    squad = make_team(engine, "Squad", 7)
    make_team(engine, "Other", 7)
    real = live_memberships.overlap_problem

    def overlapping(db, team):
        return "too alike" if team.id == squad else real(db, team)

    with monkeypatch.context() as during_the_run:
        during_the_run.setattr(live_memberships, "overlap_problem", overlapping)
        during_the_run.setattr(live_reports, "overlap_problem", overlapping)
        assert job(engine, monkeypatch, tmp_path, "--scheduled", at=NOW.replace(hour=6)) == 0
    # The overlap has cleared since (the patch is gone); the run's record still excuses the team.
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="paused"} 1.0' in text
    assert 'patterns_weekly_reports{status="ready"} 1.0' in text
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    with session_scope(engine) as db:
        (run,) = db.scalars(select(WeeklyRun))
        assert run.paused == [str(squad)] and run.withheld == 0


def test_a_crashed_run_is_recorded_by_type_and_every_report_is_missing(
    engine, monkeypatch, tmp_path, capsys
):
    from app.teams import reports as live_reports

    make_team(engine, "Confidential Squad", 7)

    def broken(*args, **kwargs):
        raise RuntimeError("made-up outage naming Confidential Squad")

    monkeypatch.setattr(live_reports, "build_report", broken)
    assert job(engine, monkeypatch, tmp_path, "--scheduled", at=NOW.replace(hour=6)) == 1
    err = capsys.readouterr().err
    assert "Weekly job crashed (RuntimeError)." in err
    assert "Confidential" not in err and "made-up outage" not in err and "Traceback" not in err
    text = exposition(engine)
    assert run_state(text) == "crashed"
    assert 'patterns_weekly_reports{status="missing"} 1.0' in text
    with session_scope(engine) as db:
        (run,) = db.scalars(select(WeeklyRun))
        assert run.error_type == "RuntimeError" and run.finished_at is not None


def test_a_run_without_its_settings_is_recorded_as_crashed(engine, monkeypatch, tmp_path):
    from app.agent.llm import OpenAILLM

    make_team(engine, "Design", 7)
    monkeypatch.setattr(
        OpenAILLM,
        "from_settings",
        lambda *a, **k: (_ for _ in ()).throw(
            LLMError("No OpenAI key: set FA_OPENAI_API_KEY in .env.")
        ),
    )
    code = job(engine, monkeypatch, tmp_path, "--scheduled", "--narrate", at=NOW.replace(hour=6))
    assert code == 1
    text = exposition(engine)
    assert run_state(text) == "crashed"
    assert 'patterns_weekly_reports{status="missing"} 1.0' in text


def test_a_killed_run_stays_running_and_is_not_finished(engine):
    make_team(engine, "Design", 7)
    with session_scope(engine) as db:
        db.add(
            WeeklyRun(
                week_start=WEEK.start,
                scheduled=True,
                every_team=True,
                started_at=NOW.replace(hour=6),
            )
        )
    text = exposition(engine)
    assert run_state(text) == "running"
    assert value(text, "patterns_weekly_scheduled_run_finished_timestamp_seconds") == 0


def test_scheduled_is_only_the_whole_last_week(engine, monkeypatch, tmp_path):
    with pytest.raises(SystemExit):
        job(engine, monkeypatch, tmp_path, "--scheduled", "--week", WEEK.start.isoformat())
    with session_scope(engine) as db:
        assert db.scalars(select(WeeklyRun)).first() is None


def test_before_any_run_nothing_is_missing_and_nothing_was_made(engine):
    text = exposition(engine)
    assert 'patterns_weekly_reports{status="missing"} 0.0' in text
    assert value(text, "patterns_weekly_report_last_made_timestamp_seconds") == 0
    assert run_state(text) == "none"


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
        "patterns_weekly_scheduled_run",
        "patterns_weekly_scheduled_run_finished_timestamp_seconds",
        "patterns_weekly_scheduled_run_armed",
        "patterns_weekly_reports",
        "patterns_weekly_reports_not_emailed",
        "patterns_weekly_briefings",
        "patterns_weekly_reports_not_briefed",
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


@pytest.mark.parametrize("stage", ["briefing", "email"])
def test_a_failed_team_stage_names_neither_the_team_nor_the_error_anywhere(
    engine, monkeypatch, tmp_path, caplog, capsys, stage
):
    import app.teams.__main__ as cli

    make_team(engine, SECRET_TEAM, 7)
    kept = Kept()
    started = []

    def start(settings):
        started.append(True)
        return observability.init_sentry(
            Settings(sentry_dsn="https://public@sentry.example.invalid/1", _env_file=None),
            transport=kept,
        )

    kind = RuntimeError if stage == "briefing" else MailError

    def broken(*args, **kwargs):
        raise kind(SECRET_ERROR)

    monkeypatch.setattr(cli.logger, "disabled", False)  # Alembic's fileConfig turns it off
    monkeypatch.setattr(cli, "init_sentry", start)
    monkeypatch.setattr(cli, "brief" if stage == "briefing" else "deliver", broken)
    monkeypatch.setattr(cli, "session_scope", lambda: session_scope(engine))
    monkeypatch.setattr(cli.settings, "data_dir", tmp_path)
    monkeypatch.setattr(cli.settings, "email_backend", "outbox")
    monkeypatch.setattr(cli.OpenAILLM, "from_settings", lambda *a, **k: ScriptedLLM([]))
    try:
        with caplog.at_level(logging.ERROR, logger="app.teams.weekly"):
            code = cli.main(["weekly", "--week", WEEK.start.isoformat(), "--agent"])
        sentry_sdk.flush()
    finally:
        sentry_sdk.get_client().close()
        sentry_sdk.get_global_scope().set_client(None)  # off again: init() stays active
    assert code == (0 if stage == "briefing" else 1)  # a failed email fails the run's exit
    assert started == [True]
    message = f"Weekly job: a team's {stage} failed ({kind.__name__})"
    (record,) = [r for r in caplog.records if r.name == "app.teams.weekly"]
    assert record.getMessage() == message
    err = capsys.readouterr().err
    assert f"{message}." in err
    (event,) = kept.events
    (raised,) = event["exception"]["values"]
    assert raised["type"] == kind.__name__
    for where in (err, str(event)):
        assert "Confidential" not in where and "made-up" not in where and "Traceback" not in where
    with session_scope(engine) as db:  # the report is kept either way
        (report,) = db.scalars(select(TeamReport))
        assert report.status == "ready"
        assert (report.emailed_at is not None) == (stage == "briefing")

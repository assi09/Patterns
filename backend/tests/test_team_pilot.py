"""The team pilot's report: counts only, demo teams left out, nothing that names anyone.

Every row here is made up by hand; the report reads no health data, so none is stored.
"""

import io
import json
from contextlib import redirect_stdout
from datetime import UTC, date, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select

from app.db.models import (
    CheckinAlert,
    CheckinMark,
    DemoAccount,
    DemoTeam,
    GoogleConnection,
    HarnessCall,
    SyncRun,
    Team,
    TeamMembership,
    TeamReport,
    UnusualNightSetting,
    User,
    WeeklyRun,
)
from app.db.session import session_scope
from app.teams import checkin, memberships, pilot

NOW = datetime(2026, 12, 4, 12, tzinfo=UTC)
SINCE, UNTIL = date(2026, 11, 17), date(2026, 12, 4)
WEEK = date(2026, 11, 23)
MEMO = "ZZ9 private words"


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


def person(db, email: str, role: str = "member") -> User:
    user = User(email=email, status="approved", role=role)
    db.add(user)
    db.flush()
    return user


def team(db, name: str, size: int, hr: bool = False) -> tuple[Team, list[User], list]:
    boss = person(db, f"boss-{name}@example.com", "supervisor")
    made = memberships.create_team(db, boss, name, None, NOW - timedelta(days=30))
    if hr:
        made.hr_id = person(db, f"hr-{name}@example.com", "hr").id
    people, rows = [], []
    for i in range(size):
        user = person(db, f"{name}{i:02d}@example.com")
        rows.append(memberships.join(db, made, user, NOW - timedelta(days=20)))
        people.append(user)
    db.flush()
    return made, people, rows


def report_row(team_id, status: str, briefed: bool = False, emailed: bool = False) -> TeamReport:
    return TeamReport(
        team_id=team_id,
        week_start=WEEK,
        status=status,
        members_total=6,
        members_included=6 if status == "ready" else 3,
        headline=MEMO,
        body={"briefing": {"items": []}} if briefed else {},
        evidence={},
        generated_by="code",
        cost_usd=0.0,
        created_at=NOW - timedelta(days=4),
        emailed_at=NOW - timedelta(days=4) if emailed else None,
    )


@pytest.fixture
def pilot_db(engine):
    with session_scope(engine) as db:
        alpha, alpha_people, alpha_rows = team(db, "Qalpha", 6, hr=True)
        beta, _, beta_rows = team(db, "Qbeta", 3)
        demo, demo_people, _ = team(db, "Qdemo", 7, hr=True)
        db.add(DemoTeam(team_id=demo.id, created_at=NOW))
        db.add_all(DemoAccount(user_id=u.id, team_id=demo.id) for u in demo_people)

        # Consents: two on check-in alerts now, one paused on an older version, one sharing.
        alpha_rows[0].checkin_alerts, alpha_rows[0].checkin_consent_version = (
            True,
            checkin.CONSENT_VERSION,
        )
        alpha_rows[1].checkin_alerts, alpha_rows[1].checkin_consent_version = (
            True,
            checkin.CONSENT_VERSION,
        )
        alpha_rows[2].checkin_alerts, alpha_rows[2].checkin_consent_version = True, "checkin-v3"
        alpha_rows[3].share_levels = True
        alpha_rows[3].levels_consent_version = memberships.LEVELS_CONSENT_VERSION
        beta_rows[0].left_at = NOW - timedelta(days=2)
        beta_rows[0].removed_by_role = "supervisor"
        db.add(UnusualNightSetting(user_id=alpha_people[4].id, enabled=True, updated_at=NOW))

        # Reports for one week: alpha ready, briefed and emailed; beta withheld; demo too.
        db.add_all(
            [
                report_row(alpha.id, "ready", briefed=True, emailed=True),
                report_row(beta.id, "withheld"),
                report_row(demo.id, "ready", briefed=True),
            ]
        )
        db.add(
            WeeklyRun(
                week_start=WEEK,
                scheduled=True,
                every_team=True,
                status="finished",
                started_at=NOW - timedelta(days=4),
                ready=1,
                withheld=1,
                paused=[],
                emailed=1,
                email_failures=0,
                briefed=1,
            )
        )

        # One check-in alert sent to HR, opened 3 hours later and marked; one withdrawn; one
        # for a made-up demo member, left out.
        sent = NOW - timedelta(days=3)
        first = CheckinAlert(
            team_id=alpha.id,
            user_id=alpha_people[0].id,
            rule="two-nights-v1",
            last_day=WEEK,
            evidence=[{"note": MEMO}],
            status="sent",
            raised_at=sent - timedelta(hours=12),
            send_after=sent,
            sent_at=sent,
        )
        second = CheckinAlert(
            team_id=alpha.id,
            user_id=alpha_people[1].id,
            rule="two-nights-v1",
            last_day=WEEK,
            evidence=[],
            status="withdrawn",
            raised_at=sent,
            send_after=sent + timedelta(hours=12),
            withdrawn_at=sent + timedelta(hours=2),
        )
        hidden = CheckinAlert(
            team_id=demo.id,
            user_id=demo_people[0].id,
            rule="two-nights-v1",
            last_day=WEEK,
            evidence=[],
            status="sent",
            raised_at=sent,
            send_after=sent,
            sent_at=sent,
        )
        db.add_all([first, second, hidden])
        db.flush()
        db.add(
            CheckinMark(
                alert_id=first.id,
                user_id=alpha.hr_id,
                role="hr",
                opened_at=sent + timedelta(hours=3),
                outcome="checked_in",
                note=MEMO,
                marked_at=sent + timedelta(hours=4),
            )
        )

        # Syncs: four members connected (one needs to reconnect), runs at two ages.
        for i, status in enumerate(["active", "active", "active", "reconnect_needed"]):
            db.add(
                GoogleConnection(
                    user_id=alpha_people[i].id,
                    encrypted_token=b"x",
                    scopes=[],
                    status=status,
                    connected_at=NOW - timedelta(days=20),
                    updated_at=NOW,
                )
            )
        for i, age, status in [(0, 1, "succeeded"), (1, 5, "succeeded"), (2, 1, "failed")]:
            db.add(
                SyncRun(
                    user_id=alpha_people[i].id,
                    source="google_health",
                    status=status,
                    range_start=WEEK,
                    range_end=WEEK + timedelta(days=7),
                    days_written=7 if status == "succeeded" else None,
                    error=MEMO if status == "failed" else None,
                    started_at=NOW - timedelta(days=age),
                    finished_at=NOW - timedelta(days=age),
                )
            )
        db.add_all(
            HarnessCall(user_id=alpha.supervisor_id, tool=tool, ok=ok, refused=refused, at=NOW)
            for tool, ok, refused in [("team_overview", True, False), ("team_case", False, True)]
        )
    return engine


def made(engine) -> dict:
    with session_scope(engine) as db:
        return pilot.report(db, SINCE, UNTIL, NOW)


def test_the_pilot_is_counted_without_its_demo_teams(pilot_db):
    out = made(pilot_db)
    assert out["scope"] == {"pilot_teams": 2, "demo_or_research_teams_left_out": 1}
    assert out["teams"]["count"] == 2 and out["teams"]["at_or_above_the_floor_of_5"] == 1
    assert out["teams"]["with_an_hr_contact"] == 1
    assert out["people"]["members_now"] == 8  # 6 + 3, one of whom left
    assert out["people"]["left_in_window_by"] == {"supervisor": 1}


def test_a_made_up_account_in_a_pilot_team_is_not_a_member(pilot_db):
    # `demo-members` fills a real team with made-up people on a local database.
    with session_scope(pilot_db) as db:
        beta = db.scalar(select(Team).where(Team.name == "Qbeta"))
        fake = person(db, "made-up@example.com")
        memberships.join(db, beta, fake, NOW - timedelta(days=1))
        db.add(DemoAccount(user_id=fake.id, team_id=beta.id))
    out = made(pilot_db)
    assert out["people"]["members_now"] == 8
    assert out["people"]["joined_in_window"] == 0  # the real members joined before the window


def test_consents_are_counted_on_their_current_versions(pilot_db):
    c = made(pilot_db)["consents"]
    assert c["checkin_alerts"]["on_current"] == 2
    assert c["checkin_alerts"]["paused_on_an_older_version"] == 1
    assert c["checkin_alerts"]["off"] == 5
    assert c["sharing_levels"]["on_current"] == 1 and c["sharing_levels"]["off"] == 7
    assert c["one_night_message_on"] == 1


def test_weekly_reports_and_the_monday_job(pilot_db):
    w = made(pilot_db)["weekly_reports"]
    assert w["total"] == {"made": 2, "ready": 1, "withheld": 1, "briefed": 1, "emailed": 1}
    assert w["ready_briefed_share"] == 1.0 and w["ready_emailed_share"] == 1.0
    assert w["monday_job"]["scheduled_runs"] == 1
    assert w["monday_job"]["by_status"] == {"finished": 1}


def test_checkins_count_what_hr_did_and_how_long_it_took(pilot_db):
    c = made(pilot_db)["checkins"]
    assert c["raised"] == 2 and c["sent"] == 1 and c["withdrawn"] == 1
    assert c["recipients"] == {"hr": 1}  # HR only since checkin-v4
    assert c["alerts_opened"] == 1 and c["outcomes"] == {"checked_in": 1}
    assert c["hours_from_sent_to_first_open"]["median"] == 3.0


def test_syncs_count_connections_and_recent_data(pilot_db):
    s = made(pilot_db)["syncs"]
    assert s["google_health"] == {"active": 3, "reconnect_needed": 1}
    assert s["members_never_connected"] == 4
    assert s["runs_in_window"]["health_success_share"] == round(2 / 3, 3)
    assert s["members_synced_within_2_days"] == 1
    assert s["days_since_last_health_sync"]["max"] == 5.0


def test_assistant_calls_split_refused_from_failed(pilot_db):
    a = made(pilot_db)["assistants"]
    assert a == {"supervisors_calling": 1, "calls": 2, "ok": 1, "refused": 1, "failed": 0}


def test_the_printed_report_names_no_one_and_quotes_nothing(pilot_db, monkeypatch):
    monkeypatch.setattr(pilot, "session_scope", lambda: session_scope(pilot_db))
    monkeypatch.setattr(pilot, "datetime", _Frozen)
    out = io.StringIO()
    with redirect_stdout(out):
        pilot.main(["--since", SINCE.isoformat(), "--until", UNTIL.isoformat()])
    printed = out.getvalue()
    assert json.loads(printed)["checkins"]["raised"] == 2
    assert "@example.com" not in printed and "ZZ9" not in printed
    with session_scope(pilot_db) as db:
        secrets = [str(i) for i in db.scalars(select(User.id))]
        secrets += [str(i) for i in db.scalars(select(Team.id))]
        secrets += list(db.scalars(select(Team.invite_code)))
        secrets += list(db.scalars(select(Team.name)))
    assert not any(s in printed for s in secrets)


def test_the_report_writes_nothing(pilot_db):
    def counts():
        with session_scope(pilot_db) as db:
            return [
                len(list(db.scalars(select(model))))
                for model in (Team, TeamMembership, TeamReport, CheckinAlert, SyncRun)
            ]

    before = counts()
    made(pilot_db)
    assert counts() == before


def test_an_empty_database_reports_zeros_not_errors(engine):
    out = made(engine)
    assert out["teams"]["count"] == 0 and out["people"]["members_now"] == 0
    assert out["weekly_reports"]["ready_briefed_share"] is None
    assert out["checkins"]["hours_from_sent_to_first_open"]["median"] is None
    assert out["syncs"]["runs_in_window"]["health_success_share"] is None


def test_a_backwards_period_is_refused(capsys):
    with pytest.raises(SystemExit):
        pilot.main(["--since", "2026-12-04", "--until", "2026-11-17"])
    assert "before" in capsys.readouterr().err


class _Frozen(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW

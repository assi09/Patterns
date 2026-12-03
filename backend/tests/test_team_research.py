"""Teams of research participants for presenting (app/teams/research.py). Every value here is
made up by `app.synthetic`; the bundle's format is what `eval/demo_research_bundle.py` writes."""

import gzip
import json
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from test_team_briefing import (
    NOW,
    engine,  # noqa: F401
)

from app.db.daily import load_daily
from app.db.models import CheckinAlert, DemoAccount, DemoTeam, Team, TeamMembership, User
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import checkin, demo, reports, research
from app.teams.demo import DemoTeamError

TODAY = NOW.date()
DAYS = 90
FIRST = TODAY - timedelta(days=DAYS)
# A sustained change in two signals over the last week, as in tests/test_checkin.py.
EXTREME = (
    Step("sleep_minutes", TODAY - timedelta(days=7), -180.0),
    Step("hrv_ms", TODAY - timedelta(days=7), -30.0),
)


def _person(seed: int, days: int = DAYS, first=FIRST, effects=()) -> dict:
    frame = generate(first, days, effects, seed=seed).frame
    values = {c: [None if v != v else float(v) for v in frame[c]] for c in frame.columns}
    return {"first": first.isoformat(), "days": days, "values": values}


def bundle(tmp_path, teams: list[tuple[str, str, int]], extreme=(), **person) -> object:
    raw = {
        "version": research.BUNDLE_VERSION,
        "teams": [
            {
                "name": name,
                "prefix": prefix,
                "dataset": "made-up",
                "members": [
                    _person(100 * t + i, effects=EXTREME if i in extreme else (), **person)
                    for i in range(size)
                ],
            }
            for t, (name, prefix, size) in enumerate(teams)
        ],
    }
    path = tmp_path / "bundle.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as handle:
        json.dump(raw, handle)
    return path


def accounts(engine):  # noqa: F811
    with session_scope(engine) as db:
        boss = User(email="lead@example.org", status="approved", role="supervisor")
        hr = User(email="people@example.org", status="approved", role="hr")
        db.add_all([boss, hr])
        db.flush()
        return boss.id, hr.id


def make(engine, path, now=NOW):  # noqa: F811
    boss_id, hr_id = accounts(engine)
    with session_scope(engine) as db:
        boss, hr = db.get(User, boss_id), db.get(User, hr_id)
        made = [
            research.create_research_team(db, boss, hr, team, now)
            for team in research.read_bundle(path, now.date())
        ]
        return boss_id, hr_id, [team.id for team in made]


def test_a_research_team_holds_the_bundles_days_as_given(engine, tmp_path):  # noqa: F811
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 6)])
    _, hr_id, [team_id] = make(engine, path)
    [given] = research.read_bundle(path, TODAY)
    with session_scope(engine) as db:
        team = db.get(Team, team_id)
        assert team.hr_id == hr_id and db.get(DemoTeam, team_id) is not None
        rows = list(db.scalars(select(TeamMembership).where(TeamMembership.team_id == team_id)))
        assert len(rows) == 6
        # Joined on their first day, so past weeks have a roster.
        assert {r.joined_at.date() for r in rows} == {FIRST}
        assert sum(r.share_levels for r in rows) == 3
        assert all(checkin.agreed(r) for r in rows)
        person = db.scalar(select(User).where(User.email == "demo-cedar-1@example.com"))
        stored = load_daily(db, person.id, reports.SOURCE, FIRST, TODAY)
    expected = given.members[0].frame
    assert stored.index[0].date() == FIRST and stored.index[-1].date() == TODAY - timedelta(1)
    for column in ("sleep_minutes", "steps", "resting_hr"):
        assert stored[column].dropna().round(6).equals(expected[column].dropna().round(6))


def test_its_reports_follow_the_privacy_floor(engine, tmp_path):  # noqa: F811
    path = bundle(
        tmp_path,
        [("Six (research data)", "demo-six", 6), ("Four (research data)", "demo-four", 4)],
    )
    _, _, [six, four] = make(engine, path)
    week = reports.last_full_week(TODAY)
    with session_scope(engine) as db:
        assert reports.build_report(db, db.get(Team, six), week, NOW).status == "ready"
        assert reports.build_report(db, db.get(Team, four), week, NOW).status == "withheld"


@pytest.mark.parametrize(
    ("name", "prefix", "message"),
    [
        ("Cedar", "demo-cedar", "research data"),  # the name must say what it holds
        ("Cedar (research data)", "cedar", "start with 'demo'"),
    ],
)
def test_a_research_team_must_be_labelled(engine, tmp_path, name, prefix, message):  # noqa: F811
    path = bundle(tmp_path, [(name, prefix, 5)])
    with pytest.raises(DemoTeamError, match=message):
        make(engine, path)


def test_the_hr_contact_must_be_an_hr_account(engine, tmp_path):  # noqa: F811
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)])
    boss_id, _ = accounts(engine)
    with session_scope(engine) as db:
        boss = db.get(User, boss_id)
        [team] = research.read_bundle(path, TODAY)
        with pytest.raises(DemoTeamError, match="HR account"):
            research.create_research_team(db, boss, boss, team, NOW)


def test_a_bundle_with_a_day_from_today_on_is_refused(tmp_path):
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)], days=DAYS + 1)
    with pytest.raises(DemoTeamError, match="from today on"):
        research.read_bundle(path, TODAY)
    path.write_bytes(gzip.compress(json.dumps({"version": 0, "teams": []}).encode()))
    with pytest.raises(DemoTeamError, match="version"):
        research.read_bundle(path, TODAY)


def test_existing_accounts_or_names_are_never_reused(engine, tmp_path):  # noqa: F811
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)])
    boss_id, hr_id, _ = make(engine, path)
    with session_scope(engine) as db:
        boss, hr = db.get(User, boss_id), db.get(User, hr_id)
        [team] = research.read_bundle(path, TODAY)
        with pytest.raises(DemoTeamError, match="already has"):
            research.create_research_team(db, boss, hr, team, NOW)
        renamed = research.ResearchTeam("Birch (research data)", team.prefix, "x", team.members)
        with pytest.raises(DemoTeamError, match="already exist"):
            research.create_research_team(db, boss, hr, renamed, NOW)


def test_a_refresh_adds_the_next_day_and_keeps_the_team(engine, tmp_path):  # noqa: F811
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)])
    boss_id, _, [team_id] = make(engine, path)
    tomorrow = NOW + timedelta(days=1)
    later = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)], days=DAYS + 1)
    with session_scope(engine) as db:
        boss = db.get(User, boss_id)
        for team in research.read_bundle(later, tomorrow.date()):
            assert research.refresh_research_team(db, boss, team, tomorrow).id == team_id
        person = db.scalar(select(User).where(User.email == "demo-cedar-1@example.com"))
        stored = load_daily(db, person.id, reports.SOURCE, FIRST, tomorrow.date())
        assert stored.index[-1].date() == TODAY
        assert db.scalar(select(func.count()).select_from(TeamMembership)) == 5
        missing = research.ResearchTeam("Fern (research data)", "demo-fern", "x", [])
        with pytest.raises(DemoTeamError, match="No research team"):
            research.refresh_research_team(db, boss, missing, tomorrow)


def test_loading_runs_the_check_in_rules_as_a_sync_would_and_only_hr_receives(engine, tmp_path):  # noqa: F811, E501
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 6)], extreme=(0,))
    boss_id, hr_id, [team_id] = make(engine, path)
    with session_scope(engine) as db:
        [alert] = db.scalars(select(CheckinAlert)).all()
        person = db.scalar(select(User).where(User.email == "demo-cedar-1@example.com"))
        assert alert.user_id == person.id and alert.team_id == team_id
        assert alert.status == "waiting"  # the person's hour first, as for anyone
        assert checkin.is_recipient(db, db.get(User, hr_id))
        assert not checkin.is_recipient(db, db.get(User, boss_id))
        assert checkin.received(db, db.get(User, boss_id)) == []


def test_removal_deletes_exactly_what_was_made(engine, tmp_path):  # noqa: F811
    from sqlalchemy import event

    @event.listens_for(engine, "connect")  # SQLite cascades only with foreign keys on
    def _fk(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)])
    boss_id, hr_id, [team_id] = make(engine, path)
    with session_scope(engine) as db:
        assert demo.remove_demo_team(db, db.get(Team, team_id)) == 5
    with session_scope(engine) as db:
        assert db.scalar(select(func.count()).select_from(DemoAccount)) == 0
        assert db.scalar(select(User).where(User.email.like("demo-cedar%"))) is None
        assert db.get(User, boss_id) is not None and db.get(User, hr_id) is not None


def test_the_command_needs_a_flag_on_a_deployed_database(monkeypatch, capsys, tmp_path):
    from app.teams import __main__ as cli

    monkeypatch.setattr(cli.settings, "database_url", "postgresql://u:p@db.example.net/x")
    path = bundle(tmp_path, [("Cedar (research data)", "demo-cedar", 5)])
    code = cli.main(["research-teams", str(path), "--supervisor", "a@b.c"])
    assert code == 1 and "--on-production" in capsys.readouterr().err

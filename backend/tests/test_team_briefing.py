"""Standalone weekly briefing, dated event warnings, privacy and delivery."""

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, delete, select

from app.agent.llm import ScriptedLLM
from app.analysis.team import team_info
from app.db.daily import save_daily
from app.db.models import Team, TeamAction, TeamChatMessage, TeamNote, TeamReport, User
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import memberships, reports
from app.teams.agent import TeamTools
from app.teams.briefing import brief, displayed_briefing
from app.teams.email import compose

NOW = datetime(2026, 10, 26, 9, tzinfo=UTC)  # a Monday
TODAY = NOW.date()
WEEK = reports.last_full_week(TODAY)
SLEEP = team_info("sleep_minutes").label
LATE = (Step("sleep_minutes", TODAY - timedelta(days=22), -75.0),)


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


def make_team(engine, size: int = 7, effects=LATE, missing_hrv: int = 0) -> str:
    start = TODAY - timedelta(days=90)
    with session_scope(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        db.add(boss)
        db.flush()
        team = memberships.create_team(db, boss, "Design", None, NOW)
        for i in range(size):
            person = User(email=f"member{i:02d}@example.com", status="approved")
            db.add(person)
            db.flush()
            frame = generate(start, 89, effects, seed=i).frame
            if i < missing_hrv:
                frame["hrv_ms"] = float("nan")
            save_daily(db, person.id, "google_health", frame)
            memberships.join(db, team, person, NOW)
        return str(team.id)


def run(engine, team_id: str, turns: list, legacy: bool = True):
    llm = ScriptedLLM(turns)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        report = reports.build_report(db, team, WEEK, NOW)
        found = brief(llm, db, team, report, TODAY, NOW, 0.1, legacy=legacy)
        db.expunge_all()
    return found, llm


@pytest.mark.parametrize("mode", ["valid", "unknown_id", "free_text", "offline"])
def test_weekly_highlights_only_use_this_reports_evidence(engine, mode):
    team_id = make_team(engine, effects=LATE + (Step("steps", TODAY - timedelta(days=22), -5000),))
    with session_scope(engine) as db:
        db.add(
            TeamChatMessage(
                team_id=uuid.UUID(team_id),
                role="supervisor",
                text="followup sentinel",
                created_at=NOW,
            )
        )

    def choose(messages):
        assert len(messages) == 2 and "followup sentinel" not in str(messages)
        findings = json.loads(messages[1]["content"])
        first = findings[0]["evidence_id"]
        answer = {
            "valid": json.dumps([first]),
            "unknown_id": json.dumps([first, "bad"]),
            "free_text": "Can you clarify?",
        }[mode]
        return ScriptedLLM.say(answer)

    found, llm = run(engine, team_id, [] if mode == "offline" else [choose])
    assert len(llm.requests) == 1 and llm.requests[0]["tools"] == []
    assert found.stop == ("selected" if mode == "valid" else "ranked_fallback")
    with session_scope(engine) as db:
        report = db.scalar(select(TeamReport))
        planted = {
            row["metric"]: report.evidence[row["evidence_id"]]["stats"]["direction"]
            for row in report.body["priorities"]
        }
        assert planted["sleep_minutes"] == planted["steps"] == "down"
        expected = report.body["priorities"][: 1 if mode == "valid" else 3]
        summary = " ".join(row["text"] for row in expected)
        briefing = report.body["briefing"]
        assert briefing["summary"].startswith(summary)
        changes = [item for item in briefing["items"] if item["kind"] == "change"]
        assert [item["evidence_ids"] for item in changes] == [
            [row["evidence_id"]] for row in expected
        ]
        assert all(row["evidence_id"] in report.evidence for row in expected)
        team = db.get(Team, uuid.UUID(team_id))
        assert summary in compose(team, report, "boss@example.com", "https://app.example").text


def test_once_a_week_and_never_for_a_withheld_report(engine):
    team_id = make_team(engine)
    turns = []
    run(engine, team_id, turns)
    again, llm = run(engine, team_id, turns)
    assert again is None and llm.requests == []
    with session_scope(engine) as db:
        assert len(db.scalars(select(TeamChatMessage)).all()) == 1

    small = make_small_team(engine)
    none, llm = run(engine, small, turns)
    assert none is None and llm.requests == []


def make_small_team(engine) -> str:
    with session_scope(engine) as db:
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        team = memberships.create_team(db, boss, "Tiny", None, NOW)
        return str(team.id)


def test_the_agent_can_find_a_challenge_that_ended_and_how_it_went(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        db.add(
            TeamAction(
                team_id=team.id,
                kind="challenge",
                title="Lights out by 23:00",
                body="Two weeks of earlier nights.",
                metric="sleep_minutes",
                starts_on=TODAY - timedelta(days=20),
                ends_on=TODAY - timedelta(days=7),
                status="approved",
                proposed_at=NOW - timedelta(days=21),
            )
        )
        db.flush()
        box = TeamTools(db, team, TODAY, NOW)
        (listed,) = box.run("team_actions", {})["actions"]
        assert listed["ended"] is True and listed["status"] == "approved"
        result = box.run("action_result", {"action_id": listed["action_id"]})
        assert result["result"][0]["tool"] == "team_change"


def test_the_weekly_command_briefs_and_emails_without_model_credentials(
    engine, monkeypatch, capsys, tmp_path
):
    import app.teams.__main__ as cli

    make_team(engine)
    monkeypatch.setattr(cli, "session_scope", lambda: session_scope(engine))
    monkeypatch.setattr(cli.settings, "data_dir", tmp_path)
    monkeypatch.setattr(cli.settings, "email_backend", "outbox")

    def no_model(*args, **kwargs):
        raise AssertionError("Fixed briefing must not require model credentials")

    monkeypatch.setattr(cli.OpenAILLM, "from_settings", no_model)
    assert cli.main(["weekly", "--week", WEEK.start.isoformat(), "--agent"]) == 0
    out = capsys.readouterr()
    assert "1 briefed by the team agent" in out.out
    (email,) = (tmp_path / "outbox").glob("*.html")
    assert "From your team agent" in email.read_text()


def test_the_supervisor_reads_the_briefing_with_the_report(engine, monkeypatch):
    from fastapi.testclient import TestClient

    from app.api import auth
    from app.api.main import create_app
    from app.auth import accounts

    team_id = make_team(engine)
    run(engine, team_id, [], legacy=False)
    app = create_app()

    def db():
        with session_scope(engine) as session:
            yield session

    app.dependency_overrides[auth.get_db] = db
    app.dependency_overrides[auth.now] = lambda: NOW
    client = TestClient(app)
    with session_scope(engine) as session:
        boss = session.scalar(select(User).where(User.email == "boss@example.com"))
        accounts.set_password(session, boss, "correct horse battery")
    token = client.post(
        "/auth/login", json={"email": "boss@example.com", "password": "correct horse battery"}
    ).json()["token"]
    body = client.get(
        f"/teams/{team_id}/reports/{WEEK.start}", headers={"Authorization": f"Bearer {token}"}
    ).json()
    assert body["briefing"]["items"][0]["metric"] == "hrv_ms"
    assert len(body["briefing"]["items"]) == 5
    assert body["briefing"]["proposals"] == 0  # reported, never a change of its own (Nov 27)
    for item in body["briefing"]["items"]:
        assert item["evidenceIds"] and all(key in body["evidence"] for key in item["evidenceIds"])


def test_what_past_notes_were_followed_by_and_which_are_coming_up(engine):
    from app.teams.agent import _team_change_moved

    release = TODAY - timedelta(days=40)
    team_id = make_team(engine, effects=(Step("sleep_minutes", release, -75.0),))
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        for category, start in (
            ("launch", release),
            ("offsite", TODAY - timedelta(days=70)),  # nothing happened after it
            ("launch", TODAY + timedelta(days=10)),
            ("workshop", TODAY + timedelta(days=60)),  # too far ahead to count
        ):
            db.add(
                TeamNote(
                    team_id=team.id,
                    category=category,
                    starts_on=start,
                    memo=f"Private words {category}",
                    created_at=NOW,
                )
            )
        db.flush()
        box = TeamTools(db, team, TODAY, NOW)
        found = box.run("note_aftermath", {})
        coming = TODAY + timedelta(days=10)
        assert [n["note"] for n in found["coming_up"]] == [f"Launch, {coming:%b} {coming.day}"]
        assert "Private words" not in str(found)  # the memo is never read here
        after = {p["note"]["category"]: p["team_after"] for p in found["past"]}
        sleep_after_release = next(e for e in after["launch"] if e["metric"] == SLEEP)
        record = box.evidence[sleep_after_release["evidence_id"]]
        assert "p_value_adjusted" in record.stats  # corrected with the other tests
        assert _team_change_moved(record) and record.stats["median_change"] < 0
        sleep_after_offsite = next(e for e in after["offsite"] if e["metric"] == SLEEP)
        assert not _team_change_moved(box.evidence[sleep_after_offsite["evidence_id"]])


def _crunch_team(engine, moved: bool, past="launch", coming=("launch",)) -> str:
    release = TODAY - timedelta(days=40)
    effects = (
        (
            Step("sleep_minutes", release, -75.0),
            Step("sleep_minutes", release + timedelta(days=14), 75.0),
        )
        if moved
        else ()
    )
    team_id = make_team(engine, effects=effects)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        db.add(TeamNote(team_id=team.id, category=past, starts_on=release, created_at=NOW))
        for i, category in enumerate(coming):
            db.add(
                TeamNote(
                    team_id=team.id,
                    category=category,
                    starts_on=TODAY + timedelta(days=10 + 6 * i),
                    created_at=NOW,
                )
            )
    return team_id


@pytest.mark.parametrize(
    ("past", "coming", "warned"),
    [
        ("launch", "launch", True),
        ("launch", "deadline", False),  # another type: not alike
        ("other", "other", False),  # two "other" events need not be alike
    ],
)
def test_a_coming_event_is_warned_about_from_a_past_one_of_its_type(engine, past, coming, warned):
    # Matched by type in code (#246): no model reads the events' words, or is asked about them.
    team_id = _crunch_team(engine, moved=True, past=past, coming=(coming,))
    found, llm = run(engine, team_id, [])
    with session_scope(engine) as db:
        briefing = db.scalar(select(TeamReport)).body.get("briefing")
    assert found is not None
    assert not any("Coming:" in str(r["messages"]) for r in llm.requests)
    summary = briefing["summary"]
    if warned:
        when = TODAY + timedelta(days=10)
        assert f"Launch on {when:%a %b} {when.day}. In the two weeks after the launch on" in summary
        assert "time asleep changed by a median -" in summary
        assert any(item["kind"] == "ahead" for item in briefing["items"])
    else:
        assert not any(item["kind"] == "ahead" for item in briefing["items"])


def test_no_warning_when_nothing_followed_the_past_event(engine):
    team_id = _crunch_team(engine, moved=False)
    found, _ = run(engine, team_id, [])
    assert found is not None and "Launch on" not in found.text


def test_each_coming_event_of_the_type_gets_its_warning_with_its_evidence(engine):
    team_id = _crunch_team(engine, moved=True, coming=("launch", "launch"))
    found, _ = run(engine, team_id, [])
    assert found is not None
    with session_scope(engine) as db:
        report = db.scalar(select(TeamReport))
        warnings = [item for item in report.body["briefing"]["items"] if item["kind"] == "ahead"]
        assert len(warnings) == 2
        for warning in warnings:
            cited = [report.evidence[key] for key in warning["evidence_ids"]]
            assert sum(e["tool"] == "team_note" for e in cited) == 2
            assert any(e["tool"] == "team_change" for e in cited)


@pytest.mark.parametrize(
    "effects", [(), LATE, LATE + (Step("steps", TODAY - timedelta(days=22), -5000),)]
)
def test_fixed_brief_keeps_five_evidenced_slots_without_model_calls(engine, effects):
    team_id = make_team(engine, effects=effects)
    llm = ScriptedLLM([])
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        report = reports.build_report(db, team, WEEK, NOW)
        found = brief(llm, db, team, report, TODAY, NOW, 0.1)
        assert found.stop == "fixed_metrics"
        assert found.cost_usd == 0 and llm.requests == []
        items = report.body["briefing"]["items"][:5]
        assert [item["metric"] for item in items] == [
            "hrv_ms",
            "sleep_minutes",
            "resting_hr",
            "steps",
            "respiratory_rate",
        ]
        assert all(item["evidence_ids"] for item in items)
        assert all(key in report.evidence for item in items for key in item["evidence_ids"])
        assert brief(llm, db, team, report, TODAY, NOW, 0.1) is None


def test_fixed_brief_keeps_missing_slot_without_inventing_a_figure():
    from app.teams.briefing import fixed_sections

    report = TeamReport(body={"sections": []}, evidence={})
    items = fixed_sections(report)
    assert len(items) == 5
    assert all(item["kind"] == "not_enough_data" for item in items)
    assert all(item["evidence_ids"] == [] for item in items)


def test_displayed_brief_keeps_only_evidenced_calendar_context():
    calendar = {
        "text": "Stored calendar context",
        "kind": "calendar",
        "metric": None,
        "evidence_ids": ["calendar"],
    }
    report = TeamReport(
        status="ready",
        created_at=NOW,
        evidence={"calendar": {}},
        body={
            "sections": [],
            "briefing": {
                "made_at": NOW.isoformat(),
                "items": [
                    calendar,
                    {**calendar, "evidence_ids": ["gone"]},
                    {**calendar, "kind": "ahead"},
                    {**calendar, "kind": "proposal"},
                ],
            },
        },
    )
    displayed = displayed_briefing(report)
    assert len(displayed["items"]) == 6
    assert displayed["items"][-1] == calendar
    assert len(report.body["briefing"]["items"]) == 4
    report.status = "withheld"
    assert displayed_briefing(report) is None


def test_fixed_brief_withholds_metric_with_only_four_contributors(engine):
    team_id = make_team(engine, missing_hrv=3)
    llm = ScriptedLLM([])
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        report = reports.build_report(db, team, WEEK, NOW)
        brief(llm, db, team, report, TODAY, NOW, 0.1)
        item = report.body["briefing"]["items"][0]
        assert item["metric"] == "hrv_ms"
        assert item["kind"] == "not_enough_data"
        assert "not enough data" in item["text"]
        assert "median" not in item["text"]
        assert not llm.requests


def test_fixed_brief_rejects_missing_evidence():
    from app.teams.briefing import fixed_sections

    report = TeamReport(
        body={"sections": [{"metric": "hrv_ms", "evidence_id": "absent"}]}, evidence={}
    )
    with pytest.raises(ValueError, match="missing its report evidence"):
        fixed_sections(report)


def test_fixed_brief_keeps_breathing_slot_when_an_old_report_has_no_readings():
    from app.teams import briefing

    items = briefing.fixed_sections(TeamReport(body={"sections": []}, evidence={}))
    assert items[-1]["metric"] == "respiratory_rate"
    assert all(item["metric"] != "recovery_score" for item in items)


def test_fixed_brief_does_not_ask_a_model_to_match_events(engine):
    team_id = _crunch_team(engine, moved=True)
    found, llm = run(engine, team_id, [], legacy=False)
    assert found.stop == "fixed_metrics"
    assert not llm.requests
    assert "Launch on" not in found.text


def test_fixed_brief_withholds_breathing_at_four_people_without_recovery_fallback(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        from app.db.models import DailyMetric

        people = db.scalars(select(User).where(User.email.like("member%"))).all()
        db.execute(
            delete(DailyMetric).where(
                DailyMetric.user_id.in_([person.id for person in people[:3]]),
                DailyMetric.metric == "respiratory_rate",
            )
        )
        db.flush()
        team = db.get(Team, uuid.UUID(team_id))
        report = reports.build_report(db, team, WEEK, NOW)
        brief(None, db, team, report, TODAY, NOW, 0.1)
        items = report.body["briefing"]["items"]
        breathing = items[4]
        assert breathing["metric"] == "respiratory_rate"
        assert "not enough data" in breathing["text"]
        assert report.evidence[breathing["evidence_ids"][0]]["stats"] == {
            "members": 4,
            "minimum_members": 5,
        }
        assert all(item["metric"] != "recovery_score" for item in items)

# ruff: noqa: F811
"""The supervisor interface must distinguish identifiers, dates and unapproved state."""

import asyncio
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from test_mcp import build
from test_team_pulse import NOW, TODAY, engine, team_of  # noqa: F401

from app.db.models import ActionObservation, HarnessSubmission, Team, TeamAction, TeamNote, User
from app.db.session import session_scope
from app.harness import tools
from app.teams import event_changes, followup


def test_tool_schemas_explain_discovery_and_action_identifiers(engine):
    listed = {t.name: t for t in asyncio.run(build(engine).list_tools())}
    for name, tool in listed.items():
        props = tool.input_schema.get("properties", {})
        if "team_id" in props:
            assert "who_am_i" in props["team_id"]["description"], name
            assert "never pass a team name" in props["team_id"]["description"], name
    props = listed["team_action_followup"].input_schema["properties"]
    assert "change_id" in props["action_id"]["description"]
    assert "change:" in props["action_id"]["description"]
    assert "not_configured" in listed["team_action_followup"].description
    assert "omit metric" in listed["team_daily_metrics"].description


def test_future_revision_mismatch_does_not_claim_an_edit_or_create_a_submission(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        event = TeamNote(team_id=team.id, memo="Generated launch", starts_on=TODAY)
        db.add(event)
        db.flush()
        event_id = event.id
        with pytest.raises(tools.HarnessError, match="may never have existed"):
            tools.change_team_event(
                db,
                boss,
                team_id,
                event_changes.EventChange(event_id=str(event_id), revision=999, operation="cancel"),
                None,
                NOW,
            )
    with session_scope(engine) as db:
        event = db.get(TeamNote, event_id)
        assert event.lifecycle == "active" and event.revisions == []
        assert db.scalar(select(func.count()).select_from(HarnessSubmission)) == 0


def test_unconfigured_followup_does_not_appear_after_approval_or_waiting(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        action = TeamAction(
            team_id=uuid.UUID(team_id),
            kind="challenge",
            title="Legacy fixture",
            body="Generated",
            starts_on=TODAY,
            ends_on=TODAY + timedelta(days=13),
        )
        db.add(action)
        db.flush()
        action.status = "approved"
        for day in [TODAY, TODAY + timedelta(days=30)]:
            result = followup.result(db, action, day)
            assert result["state"] == "not_configured" and result["figures"] == []
            assert "observation" not in result and "baseline" not in result
            assert db.get(ActionObservation, action.id) is None


def test_ready_followup_keeps_its_window_when_the_action_ends_later(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        action = TeamAction(
            team_id=uuid.UUID(team_id),
            kind="challenge",
            title="Generated action",
            body="Generated",
            status="approved",
            starts_on=TODAY,
            ends_on=TODAY + timedelta(days=13),
        )
        db.add(action)
        followup.configure(db, action)
        first = followup.result(db, action, TODAY + timedelta(days=8))
        later = followup.result(db, action, TODAY + timedelta(days=30))
        assert first["state"] == later["state"] == "ready"
        assert (
            first["observation"]
            == later["observation"]
            == {"start": str(TODAY + timedelta(days=1)), "end": str(TODAY + timedelta(days=7))}
        )
        assert first["baseline"] == later["baseline"]


def test_a_different_daily_request_has_its_own_baseline_even_without_readings(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        today = tools.team_daily_metrics(db, boss, team_id, TODAY, "today", "steps")
        yesterday = tools.team_daily_metrics(
            db, boss, team_id, TODAY, str(TODAY - timedelta(days=1)), "steps"
        )
        assert today["usual"]["end"] == str(TODAY - timedelta(days=1))
        assert yesterday["usual"]["end"] == str(TODAY - timedelta(days=2))
        assert today["usual"] != yesterday["usual"]
        assert today["metrics"][0]["change"] is None


def test_disclosure_counts_remain_reported_across_the_privacy_floor(engine):
    from app.teams import wellbeing

    team_id, people = team_of(engine, 5)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        for count in range(6):
            if count:
                member = wellbeing.membership(db, people[count - 1], team.id)
                wellbeing.save(db, member, TODAY, [count] * 5, wellbeing.CONSENT)
            result = tools.team_surveys(db, boss, team_id, TODAY, str(TODAY))
            evidence = result["who5"]["evidence"]
            assert evidence["n"] == evidence["stats"]["respondents"] == count
            assert result["disclosure"]["respondent_counts"] == "reported_even_below_minimum"
            if count < 5:
                assert evidence["stats"]["mean_score"] is None
                assert evidence["stats"]["recall_span"] is None
            else:
                assert evidence["stats"]["mean_score"] == 60
            assert "participation_list" not in result["who5"]


def test_default_report_selection_does_not_claim_a_stale_report_is_last_week(engine):
    from app.db.models import TeamReport

    team_id, _ = team_of(engine, 1)
    old_week = TODAY - timedelta(days=70)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        db.add(
            TeamReport(
                team_id=team.id,
                week_start=old_week,
                status="withheld",
                members_total=1,
                members_included=0,
                headline="Generated sparse report",
                body={},
                evidence={},
                created_at=NOW - timedelta(days=60),
            )
        )
        db.flush()
        default = tools.team_overview(db, boss, team_id, TODAY)
        assert default["selection"]["mode"] == "latest_stored_report"
        assert default["selection"]["selected_week"]["start"] == str(old_week)
        explicit = tools.team_overview(db, boss, team_id, TODAY, str(TODAY - timedelta(days=7)))
        assert explicit["report"]["state"] == "no_report"
        assert explicit["selection"]["mode"] == "explicit_week"
        assert explicit["selection"]["selected_week"] is None
        assert explicit["selection"]["requested_week"] == str(TODAY - timedelta(days=7))
        identity = tools.who_am_i(db, boss)
        assert identity["weekly_defaults"]["team_overview"] == default["selection"]["mode"]
        assert identity["weekly_defaults"]["team_metric"] == "last_completed_week"


def test_descriptive_result_does_not_advertise_a_sensitivity_analysis(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        result = tools.team_daily_metrics(db, boss, team_id, TODAY, "today", "steps")
        assert result["statistical_scope"] == {
            "significance": "not_tested",
            "sensitivity": "not_computed",
        }
        assert result["metrics"][0]["evidence"]["sufficient"] is False
        assert result["metrics"][0]["change"] is None

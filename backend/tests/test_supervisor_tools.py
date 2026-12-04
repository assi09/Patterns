# ruff: noqa: F811
"""Supervisor tools: explicit disclosure, pending writes, stale revisions and scope checks."""

import uuid
from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from test_team_pulse import NOW, TODAY, engine, team_of  # noqa: F401

from app.api.errors import ApiError
from app.db.models import CheckinAlert, CheckinMark, SupervisorAlertSharing, Team, TeamNote, User
from app.db.session import session_scope
from app.harness import approvals, tools
from app.teams import assistant_alerts, event_changes, wellbeing


def test_historical_sharing_never_restores_supervisor_alert_access(engine):
    """checkin-v4 (Dr. Romani's review, 2026-12-03): an individual alert never reaches a
    supervisor, so their assistant reads none, even an alert a supervisor received under an
    earlier rule and a member who had agreed to assistant sharing. Access remains unavailable
    regardless of historical consent."""
    team_id, people = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        member = wellbeing.membership(db, people[0], team.id)
        alert = CheckinAlert(
            team_id=team.id,
            user_id=people[0],
            rule="checkin-v3",
            last_day=TODAY,
            evidence=[{"secret": "must not leave"}],
            send_after=NOW,
            sent_at=NOW,
            status="sent",
        )
        db.add(alert)
        db.flush()
        db.add(CheckinMark(alert_id=alert.id, user_id=boss.id, role="supervisor", note="note"))
        db.add(
            SupervisorAlertSharing(
                membership_id=member.id, consent_version=assistant_alerts.CONSENT
            )
        )
        db.flush()
        assert assistant_alerts.received(db, boss, team) == []
        assert assistant_alerts.setting(db, member)["enabled"] is False
        with pytest.raises(ValueError, match="no longer available"):
            assistant_alerts.set_sharing(db, member, True, assistant_alerts.CONSENT)


def test_event_change_is_pending_preserves_id_and_history_and_rejects_conflicts(engine):
    team_id, people = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        note = TeamNote(
            team_id=team.id,
            memo="Synthetic launch",
            starts_on=TODAY,
            category="launch",
            created_at=NOW,
        )
        db.add(note)
        db.flush()
        original_id = note.id
        change = event_changes.EventChange(
            event_id=str(note.id),
            revision=0,
            operation="reschedule",
            replacement={
                "starts_on": str(TODAY + timedelta(days=2)),
                "category": "launch",
            },
        )
        receipt = tools.change_team_event(db, boss, team_id, change, None, NOW)
        assert note.starts_on == TODAY and note.revisions == []
        approvals.approve(db, boss, receipt["submission_id"], NOW)
        assert note.id == original_id and note.starts_on == TODAY + timedelta(days=2)
        assert note.revisions[0]["starts_on"] == str(TODAY)
        # The memo is the supervisor's: an assistant's edit keeps it and never copies it.
        assert note.memo == "Synthetic launch" and "Synthetic" not in str(note.revisions)
        with pytest.raises(tools.HarnessError):
            tools.change_team_event(db, boss, team_id, change, None, NOW)
        cancel = event_changes.EventChange(event_id=str(note.id), revision=1, operation="cancel")
        a = tools.change_team_event(db, boss, team_id, cancel, None, NOW)
        b = tools.change_team_event(db, boss, team_id, cancel, None, NOW)
        approvals.approve(db, boss, a["submission_id"], NOW)
        assert note.lifecycle == "cancelled"
        with pytest.raises(ApiError):
            approvals.approve(db, boss, b["submission_id"], NOW)
        removal = event_changes.EventChange(event_id=str(note.id), revision=2, operation="delete")
        receipt = tools.change_team_event(db, boss, team_id, removal, None, NOW)
        approvals.approve(db, boss, receipt["submission_id"], NOW)
        assert note.lifecycle == "archived" and db.get(TeamNote, original_id) is not None
        assert tools.team_events(db, boss, team_id)["events"] == []
        assert db.scalar(select(TeamNote.id)) == original_id
        with pytest.raises(tools.HarnessError):
            tools.change_team_event(db, db.get(User, people[0]), team_id, removal, None, NOW)


def test_an_edit_held_with_a_title_is_approved_without_it(engine):
    # Held before types were required: the replacement's free title is dropped on approval.
    from app.db.models import HarnessSubmission

    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        note = TeamNote(team_id=team.id, category="launch", starts_on=TODAY, created_at=NOW)
        db.add(note)
        db.flush()
        replacement = {"title": "Sara's leave", "starts_on": str(TODAY + timedelta(days=1))}
        change = {
            "event_id": str(note.id),
            "revision": 0,
            "operation": "reschedule",
            "replacement": replacement,
        }
        row = HarnessSubmission(
            user_id=boss.id, team_id=team.id, kind="team_event", payload={"event_change": change}
        )
        db.add(row)
        db.flush()
        approvals.approve(db, boss, str(row.id), NOW)
        assert (note.category, note.starts_on, note.memo) == ("other", TODAY + timedelta(1), None)
        assert "Sara" not in str(note.revisions)


@pytest.mark.parametrize(
    "replacement",
    [
        None,
        {"category": "launch", "starts_on": "2026-12-03", "ends_on": "2026-12-01"},
        {"category": "launch"},
        {"starts_on": "2026-12-03"},
        {"category": "launch", "starts_on": "2026-12-03", "title": "x"},
    ],
)
def test_event_replacement_must_be_complete_and_ordered(replacement):
    with pytest.raises(ValidationError):
        event_changes.EventChange(
            event_id=str(uuid.uuid4()), revision=0, operation="edit", replacement=replacement
        )


def test_history_dates_do_not_rewrite_the_past(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        note = TeamNote(team_id=team.id, memo="Made-up launch", starts_on=TODAY, created_at=NOW)
        db.add(note)
        db.flush()
        event_changes.apply(
            db,
            team,
            event_changes.EventChange(
                event_id=str(note.id),
                revision=0,
                operation="reschedule",
                replacement={
                    "category": "launch",
                    "starts_on": str(TODAY + timedelta(days=4)),
                },
            ),
            NOW + timedelta(days=1),
        )
        old = event_changes.as_known(note, TODAY)
        new = event_changes.as_known(note, TODAY + timedelta(days=1))
        assert old.starts_on == TODAY and len(old.revisions) == 0
        assert new.starts_on == TODAY + timedelta(days=4) and len(new.revisions) == 1
        assert note.starts_on == new.starts_on  # no database mutation by historical reads


def test_new_tools_are_registered_and_enforce_roles_through_mcp(engine):
    import asyncio

    from test_mcp import build, call

    team_id, people = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss_id = team.supervisor_id
        member = wellbeing.membership(db, people[0], team.id)
        member.joined_at = NOW - timedelta(days=30)
        wellbeing.save(db, member, TODAY - timedelta(days=7), [0, 1, 2, 3, 4], wellbeing.CONSENT)
    server = build(engine)
    catalog = {t.name: t for t in asyncio.run(server.list_tools())}
    assert {
        "team_surveys",
        "team_action_followup",
        "team_events",
        "change_team_event",
    } <= catalog.keys()
    schema = str(catalog["change_team_event"].input_schema)
    assert "starts_on" in schema and "ends_on" in schema and "category" in schema
    for tool in ("team_surveys", "team_events"):
        arguments = {"team_id": team_id}
        if tool == "team_surveys":
            arguments["week"] = str(TODAY - timedelta(days=7))
        error, _ = call(server, people[0], tool, **arguments)
        assert error
        error, result = call(server, boss_id, tool, **arguments)
        assert not error
        if tool == "team_surveys":
            assert result["who5"]["evidence"]["sufficient"] is False
            assert result["who5"]["evidence"]["n"] == 1
            assert result["who5"]["evidence"]["stats"]["mean_score"] is None
            assert result["disclosure"]["individual_answers"] == "never_returned"

            def keys(value):
                if isinstance(value, dict):
                    for key, item in value.items():
                        yield key
                        yield from keys(item)
                elif isinstance(value, list):
                    for item in value:
                        yield from keys(item)

            # Descriptive metadata can say answers are never returned; actual row fields cannot.
            assert not {
                "answers",
                "responses",
                "participant_ids",
                "respondent_ids",
                "membership_id",
                "user_id",
                "email",
            }.intersection(keys(result))
            assert str(people[0]) not in str(result)


def test_approval_revalidates_a_malformed_saved_payload(engine):
    from app.db.models import HarnessSubmission

    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        row = HarnessSubmission(
            user_id=boss.id,
            team_id=team.id,
            kind="team_event",
            payload={"title": "Synthetic launch", "starts_on": "not-a-date"},
        )
        db.add(row)
        db.flush()
        with pytest.raises(ApiError) as error:
            approvals.approve(db, boss, str(row.id), NOW)
        assert error.value.code == "invalid_event"
        assert row.status == "pending"


def test_recorded_change_receipt_exposes_the_actual_fixed_dates(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        boss = db.get(User, team.supervisor_id)
        change = tools.TeamChangeIn(
            request_id="fixed-window-test",
            play="meeting_free_day",
            starts_on=TODAY,
            ends_on=TODAY + timedelta(days=13),
        )
        receipt = tools.record_team_change(db, boss, team_id, change, None, NOW, TODAY)
        assert receipt["tracking"] is None  # no additional single-metric observation
        assert receipt["fixed_followup"]["observation"] == {
            "start": str(TODAY + timedelta(days=1)),
            "end": str(TODAY + timedelta(days=7)),
        }
        repeat = tools.record_team_change(db, boss, team_id, change, None, NOW, TODAY)
        assert repeat["fixed_followup"] == receipt["fixed_followup"] and repeat["repeat"] is True

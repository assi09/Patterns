# ruff: noqa: F811 (the fixtures imported from test_coach)
"""A decision recorded through MCP (docs/change-memory.md): a pending draft only the app can
confirm, idempotent on the caller's request id, linked only to what the supervisor named, tracked
only when asked, and whether the team tried it kept apart from approval."""

import asyncio
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select
from test_coach import NOW, TODAY, WEEK, engine, make_team  # noqa: F401
from test_mcp import build as build_mcp
from test_mcp import call as call_mcp
from test_supervisor_view import api_client, boss, reported, team_of

from app.db.models import Notification, TeamAction, TeamActionMark, TeamNote, User
from app.db.session import session_scope
from app.harness import tools
from app.harness.tools import HarnessError, TeamChangeIn
from app.teams import actions as team_actions
from app.teams import playbook, view

TOKEN = uuid.uuid4()


def record(db, team_id: str, user=None, now=NOW, today=TODAY, **change) -> dict:
    fields = {"request_id": "req-evening-1", "play": "evening_boundary"}
    fields |= {"starts_on": today + timedelta(days=3)} | change
    fields.setdefault("ends_on", fields["starts_on"] + timedelta(days=13))
    return tools.record_team_change(
        db, user or boss(db), team_id, TeamChangeIn(**fields), TOKEN, now, today
    )


def drafts(db, team_id: str) -> list[TeamAction]:
    team = team_of(db, team_id)
    return db.scalars(select(TeamAction).where(TeamAction.team_id == team.id)).all()


def notified(db) -> int:
    return db.scalar(select(func.count()).select_from(Notification))


def test_a_recorded_change_waits_for_the_app_and_tells_nobody(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        out = record(db, team_id)
        [action] = drafts(db, team_id)
        assert notified(db) == 0
    assert out["status"] == "pending" and out["members_notified"] == 0
    assert out["shown_in_app"] == "Suggested in chat — awaiting your confirmation"
    assert out["title"] == playbook.PLAY["evening_boundary"].title
    assert out["tracking"] is None and out["linked_event_id"] is None
    assert (action.status, action.source, action.token_id) == ("proposed", "assistant", TOKEN)
    assert action.metric is None and action.comparison is None  # not tracked, never measured
    assert action.ends_on == TODAY + timedelta(days=16)  # the end it was given
    assert action.implementation is None


def test_a_retry_returns_the_same_record_and_a_reused_id_is_refused(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        first = record(db, team_id)
        again = record(db, team_id)
        assert len(drafts(db, team_id)) == 1
        with pytest.raises(HarnessError, match="already used for a different change"):
            record(db, team_id, play="meeting_free_day")
    assert again["change_id"] == first["change_id"] and again["repeat"] is True


def test_a_retry_racing_the_first_returns_the_first(engine, monkeypatch):
    """Two calls with one request_id at once: the second meets the unique request id when it
    writes, and returns the record the first one made instead of an error."""
    team_id = make_team(engine)
    with session_scope(engine) as db:
        first = record(db, team_id)
    real = tools._repeat
    calls = []

    def unseen_once(db, team, change, ends_on):
        calls.append(1)
        return None if len(calls) == 1 else real(db, team, change, ends_on)

    monkeypatch.setattr(tools, "_repeat", unseen_once)
    # The race: neither the request id nor the same-change check sees the first record yet.
    monkeypatch.setattr(tools.playbook, "same_change", lambda *args: None)
    with session_scope(engine) as db:
        again = record(db, team_id)
        assert len(drafts(db, team_id)) == 1
    assert again["change_id"] == first["change_id"] and len(calls) == 2


@pytest.mark.parametrize(
    "change, refused",
    [
        ({"starts_on": TODAY - timedelta(days=1)}, "starts_on"),
        ({"starts_on": TODAY + timedelta(days=61)}, "starts_on"),
        ({"ends_on": TODAY + timedelta(days=2)}, "ends_on"),  # before it starts
        ({"ends_on": TODAY + timedelta(days=70)}, "ends_on"),
        ({"event_id": str(uuid.uuid4())}, "event_id"),
        ({"finding": {"report_id": str(uuid.uuid4()), "evidence_id": "abc"}}, "finding"),
        (
            {"tracking": {"metric": "mood", "observe_from": TODAY, "observe_to": TODAY}},
            "tracking.metric",
        ),
        (
            {
                "tracking": {
                    "metric": "sleep_minutes",
                    "observe_from": TODAY - timedelta(days=7),  # an outcome already seen
                    "observe_to": TODAY,
                }
            },
            "chosen before any outcome exists",
        ),
    ],
)
def test_a_bad_record_is_refused_naming_its_field_and_stores_nothing(engine, change, refused):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        with pytest.raises(HarnessError, match=refused):
            record(db, team_id, **change)
        assert drafts(db, team_id) == []


def test_only_the_teams_own_supervisor_can_record(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        other = User(email="other@example.com", status="approved", role="supervisor")
        member = db.scalar(select(User).where(User.role == "member"))
        db.add(other)
        db.flush()
        for who in (other, member):
            with pytest.raises(HarnessError):
                record(db, team_id, user=who)
        assert drafts(db, team_id) == []


def test_links_are_only_to_the_teams_own_event_and_finding(engine):
    team_id = reported(engine)
    with session_scope(engine) as db:
        team = team_of(db, team_id)
        event = TeamNote(team_id=team.id, text="Release", starts_on=TODAY, category="deadline")
        db.add(event)
        db.flush()
        overview = view.overview(db, team, WEEK.start, TODAY)
        line = (overview["this_week_vs_previous_four"]["changed"] or [None])[0] or (
            overview["this_week_vs_previous_four"]["steady"][0]
        )
        finding = {"report_id": overview["report"]["report_id"], "evidence_id": line["evidence_id"]}
        out = record(db, team_id, event_id=str(event.id), finding=finding)
        [action] = drafts(db, team_id)
    assert out["linked_event_id"] == str(event.id)
    assert out["linked_finding"] == finding
    assert action.finding_evidence_id == finding["evidence_id"]


def test_a_tracked_change_is_observed_only_and_never_measured_against_the_28_days(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        tracking = {
            "metric": "sleep_minutes",
            "observe_from": TODAY + timedelta(days=4),
            "observe_to": TODAY + timedelta(days=4),  # the first night only
        }
        out = record(db, team_id, tracking=tracking, ends_on=TODAY + timedelta(days=5))
        team = team_of(db, team_id)
        [action] = drafts(db, team_id)
        team_actions.decide(db, team, action, True, NOW)
        later = TODAY + timedelta(days=30)
        assert playbook.results_of(db, team, later) == {}
        [followed] = view.follow_up(db, team, later)
    assert out["tracking"]["comparison"] == "observation only"
    assert action.comparison == "observation_only" and action.metric == "sleep_minutes"
    assert followed["state"] == "ended" and "result" not in followed


def test_whether_it_was_tried_is_the_supervisors_report_and_known_only_from_then(engine):
    team_id = make_team(engine)
    client, auth = api_client(engine, "boss@example.com")
    with session_scope(engine) as db:
        record(db, team_id, starts_on=TODAY)
        [action] = drafts(db, team_id)
        action_id = str(action.id)
    url = f"/teams/{team_id}/actions/{action_id}/implementation"
    refused = client.put(url, json={"tried": True}, headers=auth)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_approved"
    listed = client.get(f"/teams/{team_id}/actions", headers=auth).json()
    assert listed[0]["source"] == "assistant" and listed[0]["implementation"] is None
    approved = client.post(f"/teams/{team_id}/actions/{action_id}/approve", headers=auth)
    assert approved.status_code == 200
    marked = client.put(url, json={"tried": True}, headers=auth).json()
    assert marked["implementation"] == "tried" and marked["implementationAt"]
    cleared = client.put(url, json={"tried": None}, headers=auth).json()
    assert cleared["implementation"] is None and cleared["implementationAt"] is None
    with session_scope(engine) as db:
        [action] = drafts(db, team_id)
        assert [m.implementation for m in marks(db, action)] == ["tried", None]  # both kept


def marks(db, action) -> list[TeamActionMark]:
    return db.scalars(
        select(TeamActionMark)
        .where(TeamActionMark.action_id == action.id)
        .order_by(TeamActionMark.marked_at)
    ).all()


def test_a_correction_or_undo_leaves_an_earlier_day_as_it_was_on_record(engine):
    """Yes on Monday, No on Wednesday, then undone on Thursday: Tuesday still reads tried,
    read again in a fresh session after each step."""
    team_id = make_team(engine)
    monday = NOW  # 2026-10-26 is a Monday
    tuesday, wednesday, thursday = (TODAY + timedelta(days=d) for d in (1, 2, 3))
    with session_scope(engine) as db:
        record(db, team_id, starts_on=TODAY)
        [action] = drafts(db, team_id)
        team_actions.decide(db, team_of(db, team_id), action, True, monday)
        team_actions.mark_implementation(db, action, True, monday)

    def on(day):
        with session_scope(engine) as db:
            [followed] = view.follow_up(db, team_of(db, team_id), day)
            return followed["tried"]

    def mark(tried, at):
        with session_scope(engine) as db:
            [action] = drafts(db, team_id)
            team_actions.mark_implementation(db, action, tried, at)

    assert on(tuesday) == "reported tried by the supervisor"
    mark(False, monday + timedelta(days=2))
    assert on(tuesday) == "reported tried by the supervisor"
    assert on(wednesday) == "reported not tried by the supervisor"
    mark(None, monday + timedelta(days=3))
    assert on(tuesday) == "reported tried by the supervisor"
    assert on(wednesday) == "reported not tried by the supervisor"
    assert on(thursday) == "not reported: whether the team tried it is unknown"


def test_a_one_day_decision_keeps_its_one_day_and_needs_its_end_stated(engine):
    """'Keep Thursday evening free', saved without tracking: no length is picked for it."""
    team_id = make_team(engine)
    server = build_mcp(engine)
    with session_scope(engine) as db:
        boss_id = boss(db).id
    today = date.today()
    thursday = today + timedelta(days=(3 - today.weekday()) % 7 or 7)
    change = {"request_id": "thursday-0001", "play": "evening_boundary", "starts_on": str(thursday)}
    error, text = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=change)
    assert error and "ends_on" in text
    with session_scope(engine) as db:
        assert drafts(db, team_id) == []
    change["ends_on"] = str(thursday)
    for _ in range(2):  # saved, then retried
        error, out = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=change)
        assert not error and (out["starts_on"], out["ends_on"]) == (str(thursday), str(thursday))
    client, auth = api_client(engine, "boss@example.com")
    [listed] = client.get(f"/teams/{team_id}/actions", headers=auth).json()
    assert (listed["startsOn"], listed["endsOn"]) == (str(thursday), str(thursday))
    assert listed["status"] == "proposed" and listed["metric"] is None


def test_an_approved_change_is_unknown_until_reported(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        record(db, team_id, starts_on=TODAY)
        team = team_of(db, team_id)
        [action] = drafts(db, team_id)
        team_actions.decide(db, team, action, True, NOW)
        [followed] = view.follow_up(db, team, TODAY + timedelta(days=20))
    assert followed["state"] == "ended"
    assert followed["tried"] == "not reported: whether the team tried it is unknown"


def test_a_change_not_started_cannot_be_marked(engine):
    team_id = make_team(engine)
    client, auth = api_client(engine, "boss@example.com")
    with session_scope(engine) as db:
        record(db, team_id)  # starts in three days
        [action] = drafts(db, team_id)
        team_actions.decide(db, team_of(db, team_id), action, True, NOW)
        action_id = str(action.id)
    response = client.put(
        f"/teams/{team_id}/actions/{action_id}/implementation", json={"tried": False}, headers=auth
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "not_started"


# Through the MCP server itself


def test_mcp_records_a_draft_and_offers_no_way_to_decide_it(engine):
    team_id = make_team(engine)
    server = build_mcp(engine)
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert "record_team_change" in names
    for verb in ("approve", "decline", "decide", "delete", "edit", "tried", "implement"):
        assert not any(verb in name for name in names), verb
    with session_scope(engine) as db:
        boss_id = boss(db).id
    today = date.today()
    change = {"request_id": "mcp-req-0001", "play": "meeting_free_day"}
    change |= {"starts_on": str(today), "ends_on": str(today)}
    error, out = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=change)
    error2, again = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=change)
    assert not error and not error2 and out["status"] == "pending"
    assert again["change_id"] == out["change_id"]
    smuggled = change | {"request_id": "mcp-req-0002", "status": "approved"}
    error, text = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=smuggled)
    assert error  # extra fields are refused by the schema
    with session_scope(engine) as db:
        assert [a.status for a in drafts(db, team_id)] == ["proposed"]
        assert notified(db) == 0


def test_mcp_refuses_another_supervisors_team_as_no_such_team(engine):
    team_id = make_team(engine)
    server = build_mcp(engine)
    with session_scope(engine) as db:
        other = User(email="other@example.com", status="approved", role="supervisor")
        db.add(other)
        db.flush()
        other_id = other.id
    change = {"request_id": "mcp-req-0003", "play": "step_goal"}
    change |= {"starts_on": str(date.today()), "ends_on": str(date.today())}
    error, text = call_mcp(server, other_id, "record_team_change", team_id=team_id, change=change)
    assert error and "No such team" in text


def test_an_event_category_survives_approval(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        boss_user = boss(db)
        event = tools.TeamEventIn(title="Release", starts_on=TODAY, category="deadline")
        held = tools.send_team_event(db, boss_user, team_id, event, TOKEN, NOW)
        from app.harness import approvals

        approvals.approve(db, boss_user, held["submission_id"], NOW)
        note = db.scalar(select(TeamNote))
    assert note.category == "deadline"


def test_a_change_title_is_never_free_text_through_mcp(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        out = record(db, team_id)
    assert out["title"] in {p.title for p in playbook.PLAYS}
    with session_scope(engine) as db:
        [action] = drafts(db, team_id)
        action.title = "Quiet mornings for Dana"  # as if edited in the app
        db.flush()
        assert view.action_title(action) == out["title"]


def test_the_playbook_ids_are_the_schemas_choices_and_anything_else_is_refused(engine):
    """The live run's assistant tried free text twice before finding the id: the ids are now the
    input schema's choices, taken from the playbook itself."""
    import pydantic

    from app.db.models import HarnessCall

    schema = TeamChangeIn.model_json_schema()["properties"]["play"]
    assert schema["enum"] == list(playbook.PLAY)
    tools_listed = asyncio.run(build_mcp(engine).list_tools())
    [tool] = [t for t in tools_listed if t.name == "record_team_change"]
    assert list(playbook.PLAY) == _enum_of(tool.input_schema)
    for bad in ("custom", "four_day_week", "One meeting-free day a week"):
        with pytest.raises(pydantic.ValidationError):
            TeamChangeIn(request_id="schema-0001", play=bad, starts_on=TODAY, ends_on=TODAY)
    team_id = make_team(engine)
    server = build_mcp(engine)
    with session_scope(engine) as db:
        boss_id = boss(db).id
    today = date.today()
    free = {"request_id": "schema-0002", "play": "One meeting-free day a week"}
    free |= {"starts_on": str(today), "ends_on": str(today)}
    error, text = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=free)
    assert error and "meeting_free_day" in text  # the refusal names the choices
    # Two days back: the server dates in its own timezone (UTC unless set), so the machine's
    # "yesterday" is still the server's today for a few hours after local midnight east of UTC.
    past = free | {"play": "meeting_free_day", "starts_on": str(today - timedelta(days=2))}
    error, _ = call_mcp(server, boss_id, "record_team_change", team_id=team_id, change=past)
    assert error
    with session_scope(engine) as db:
        assert drafts(db, team_id) == []
        logged = db.scalars(select(HarnessCall).where(HarnessCall.tool == "record_team_change"))
        # The server's log counts calls that reach the handler: the past start, refused there.
        # The schema refusal never reaches it; only the client's transcript shows it.
        assert [c.ok for c in logged] == [False]


def _enum_of(schema: dict) -> list[str]:
    """The play choices in a tool's input schema, wherever the SDK put the change's model."""
    change = schema["properties"]["change"]
    if "$ref" in change:
        change = schema["$defs"][change["$ref"].rsplit("/", 1)[-1]]
    return change["properties"]["play"]["enum"]


# --- one change is held once, whoever records it (playbook.same_change) ---


def test_the_same_change_under_a_new_request_id_returns_the_record_on_file(engine):
    """A new session that does not look first sends the same change with a new request id: it
    gets the record already on file, and no second draft is made."""
    team_id = make_team(engine)
    with session_scope(engine) as db:
        first = record(db, team_id)
    with session_scope(engine) as db:
        again = record(db, team_id, request_id="req-evening-new-session")
        assert len(drafts(db, team_id)) == 1
    assert again["change_id"] == first["change_id"]
    assert again["repeat"] is True and again["already_on_record"] is True


@pytest.mark.parametrize("shift_start, shift_end", [(2, 2), (-1, 5), (7, 0)])
def test_a_change_overlapping_the_same_change_is_refused_and_nothing_is_recorded(
    engine, shift_start, shift_end
):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        first = record(db, team_id)
        starts = TODAY + timedelta(days=3 + shift_start)
        ends = TODAY + timedelta(days=16 + shift_end)
    with session_scope(engine) as db, pytest.raises(HarnessError, match=first["change_id"]):
        record(db, team_id, request_id="req-evening-other", starts_on=starts, ends_on=ends)
    with session_scope(engine) as db:
        assert len(drafts(db, team_id)) == 1


def test_the_same_change_with_other_links_is_refused_not_merged(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        record(db, team_id)
    tracking = {"metric": "sleep_minutes", "observe_from": TODAY + timedelta(days=3)}
    tracking["observe_to"] = tracking["observe_from"] + timedelta(days=6)
    with session_scope(engine) as db, pytest.raises(HarnessError, match="already on record"):
        record(db, team_id, request_id="req-evening-tracked", tracking=tracking)


def test_other_changes_days_and_declined_records_do_not_block(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        first = record(db, team_id)
        # Days after the first ends, and another change on the same days: both are new.
        later = TODAY + timedelta(days=17)
        record(db, team_id, request_id="req-later", starts_on=later)
        record(db, team_id, request_id="req-steps", play="step_goal")
        assert len(drafts(db, team_id)) == 3
    with session_scope(engine) as db:
        team = team_of(db, team_id)
        declined = next(a for a in drafts(db, team_id) if str(a.id) == first["change_id"])
        team_actions.decide(db, team, declined, False, NOW)
    with session_scope(engine) as db:  # declined is history, so the same change can be planned
        again = record(db, team_id, request_id="req-evening-after-decline")
        assert again["change_id"] != first["change_id"] and "repeat" not in again


def test_the_app_refuses_to_start_a_change_already_on_record(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        team = team_of(db, team_id)
        made = playbook.start_change(
            db,
            team,
            play="evening_boundary",
            metric=None,
            title=None,
            body=None,
            starts_on=TODAY + timedelta(days=1),
            days=None,
            source="supervisor",
            status="proposed",
            now=NOW,
        )
        with pytest.raises(playbook.DuplicateChange) as refused:
            playbook.start_change(
                db,
                team,
                play="evening_boundary",
                metric=None,
                title=None,
                body=None,
                starts_on=TODAY + timedelta(days=5),
                days=None,
                source="agent",
                status="proposed",
                now=NOW,
            )
        assert refused.value.existing.id == made.id
        # A change in the supervisor's own words is the same change only with the same title.
        own = {"play": playbook.CUSTOM, "metric": "steps", "body": "Walk at lunch."}
        playbook.start_change(
            db,
            team,
            title="Lunch walks",
            starts_on=TODAY + timedelta(days=1),
            days=7,
            source="supervisor",
            status="proposed",
            now=NOW,
            **own,
        )
        playbook.start_change(
            db,
            team,
            title="Stairs only",
            starts_on=TODAY + timedelta(days=1),
            days=7,
            source="supervisor",
            status="proposed",
            now=NOW,
            **own,
        )
        with pytest.raises(playbook.DuplicateChange):
            playbook.start_change(
                db,
                team,
                title=" lunch WALKS ",
                starts_on=TODAY + timedelta(days=3),
                days=7,
                source="supervisor",
                status="proposed",
                now=NOW,
                **own,
            )
        assert len(drafts(db, team_id)) == 3


def test_the_start_route_answers_409_for_a_change_already_on_record(engine):
    team_id = make_team(engine)
    client, auth = api_client(engine, "boss@example.com")
    plan = {"play": "evening_boundary"}
    assert client.post(f"/teams/{team_id}/actions", headers=auth, json=plan).status_code == 201
    again = client.post(f"/teams/{team_id}/actions", headers=auth, json=plan)
    assert again.status_code == 409 and again.json()["error"]["code"] == "duplicate_change"
    with session_scope(engine) as db:
        assert len(drafts(db, team_id)) == 1


def test_fresh_mcp_servers_do_not_duplicate_a_decision_or_notify_members(engine):
    """A later assistant session has no prior calls or request id to reuse."""
    team_id = make_team(engine)
    with session_scope(engine) as db:
        boss_id = boss(db).id
    start = date.today() + timedelta(days=3)
    change = {
        "play": "evening_boundary",
        "starts_on": str(start),
        "ends_on": str(start + timedelta(days=13)),
    }
    ids = []
    for index in range(3):
        # A new MCP server and auth context each time; only database state persists.
        server = build_mcp(engine)
        error, out = call_mcp(
            server,
            boss_id,
            "record_team_change",
            team_id=team_id,
            change=change | {"request_id": str(uuid.uuid4())},
        )
        assert not error
        ids.append(out["change_id"])
        assert out["status"] == "pending" and out["members_notified"] == 0
        if index:
            assert out["repeat"] is True and out["already_on_record"] is True
    assert len(set(ids)) == 1
    error, reason = call_mcp(
        build_mcp(engine),
        boss_id,
        "record_team_change",
        team_id=team_id,
        change=change
        | {"request_id": str(uuid.uuid4()), "ends_on": str(start + timedelta(days=14))},
    )
    assert error and "already on record" in reason
    with session_scope(engine) as db:
        [stored] = drafts(db, team_id)
        assert str(stored.id) == ids[0] and stored.status == "proposed"
        assert notified(db) == 0

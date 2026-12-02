# ruff: noqa: F811
"""Real row-lock checks for event revisions and one-time follow-up notifications."""

import threading
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_hr_invite_postgres import ADMIN_URL, NOW, engine  # noqa: F401

from app.api.errors import ApiError
from app.db.models import HarnessSubmission, Notification, TeamAction, TeamNote, User
from app.harness import approvals
from app.teams import followup, memberships

pytestmark = pytest.mark.skipif(not ADMIN_URL, reason="FA_TEST_POSTGRES_URL is not set")


def test_distinct_pending_edits_cannot_overwrite_a_newer_revision(engine):
    with Session(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        db.add(boss)
        db.flush()
        team = memberships.create_team(db, boss, "Synthetic team", None, NOW)
        note = TeamNote(team_id=team.id, text="Synthetic launch", starts_on=NOW.date())
        db.add(note)
        db.flush()
        rows = [
            HarnessSubmission(
                user_id=boss.id,
                team_id=team.id,
                kind="team_event",
                payload={
                    "event_change": {"event_id": str(note.id), "revision": 0, "operation": "cancel"}
                },
            )
            for _ in range(2)
        ]
        db.add_all(rows)
        db.commit()
        boss_id, ids = boss.id, [str(row.id) for row in rows]
    first = Session(engine)
    approvals.approve(first, first.get(User, boss_id), ids[0], NOW)
    outcome = {}

    def second():
        with Session(engine) as db:
            try:
                approvals.approve(db, db.get(User, boss_id), ids[1], NOW)
                db.commit()
                outcome["applied"] = True
            except ApiError as exc:
                outcome["error"] = exc.code

    thread = threading.Thread(target=second)
    thread.start()
    thread.join(0.5)
    try:
        assert thread.is_alive()
    finally:
        first.commit()
        first.close()
    thread.join(10)
    assert outcome == {"error": "event_changed"}
    with Session(engine) as db:
        assert len(db.scalar(select(TeamNote)).revisions) == 1


def test_two_background_workers_create_one_ready_notification(engine):
    with Session(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        db.add(boss)
        db.flush()
        team = memberships.create_team(db, boss, "Synthetic team", None, NOW)
        action = TeamAction(
            team_id=team.id,
            kind="challenge",
            title="Synthetic action",
            body="Made-up",
            starts_on=NOW.date() - timedelta(days=8),
            ends_on=NOW.date(),
            status="approved",
        )
        db.add(action)
        followup.configure(db, action)
        db.commit()
    first = Session(engine)
    assert followup.notify_ready(first, NOW, lambda _: "UTC") == 1
    outcome = {}

    def second():
        with Session(engine) as db:
            outcome["count"] = followup.notify_ready(db, NOW, lambda _: "UTC")
            db.commit()

    thread = threading.Thread(target=second)
    thread.start()
    thread.join(2)
    try:
        assert not thread.is_alive()  # skip_locked: the other worker owns this observation
        assert outcome == {"count": 0}
    finally:
        first.commit()
        first.close()
    thread.join(10)
    with Session(engine) as db:
        assert followup.notify_ready(db, NOW, lambda _: "UTC") == 0
        assert db.scalar(select(func.count()).select_from(Notification)) == 1

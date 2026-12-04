# ruff: noqa: F811 (pytest fixtures imported from test_checkin)
"""Removing someone who left (app/teams/memberships.py `remove`, docs/teams.md): the team's
supervisor or HR contact ends a membership by email, with the same reply whether or not the
address was a member, so the supervisor still never learns who joined."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from test_checkin import NOW, client, engine, make_team, raise_now, signed_in  # noqa: F401

from app.api import checkins
from app.db.models import CheckinAlert, Team, TeamEvent, TeamMembership, User
from app.db.session import session_scope
from app.email import Email, MailError
from app.teams import disconnects, memberships

REPLY = "If they were in Design, they are no longer counted from now on."


class Outbox:
    def __init__(self, fail: bool = False):
        self.sent: list[Email] = []
        self.fail = fail

    def send(self, email: Email) -> None:
        if self.fail:
            raise MailError("Email is not set up.")
        self.sent.append(email)


@pytest.fixture
def outbox(client):
    box = Outbox()
    client.app.dependency_overrides[checkins.get_mailer] = lambda: box
    checkins.removal_throttle._failures.clear()
    return box


@pytest.fixture
def team_id(engine):
    return make_team(engine)


def remove(client, engine, team_id, email, by="boss@example.com"):
    headers = signed_in(client, engine, by)
    return client.post(f"/teams/{team_id}/removals", headers=headers, json={"email": email})


def active(engine, team_id, email) -> bool:
    with session_scope(engine) as db:
        person = db.scalar(select(User).where(User.email == email))
        return (
            db.scalar(
                select(TeamMembership).where(
                    TeamMembership.team_id == uuid.UUID(team_id),
                    TeamMembership.user_id == person.id,
                    TeamMembership.left_at.is_(None),
                )
            )
            is not None
        )


def test_the_supervisor_removes_a_member_who_left(client, engine, team_id, outbox):
    response = remove(client, engine, team_id, "  Member03@Example.com ")
    assert response.status_code == 202 and response.json() == {"message": REPLY}
    assert not active(engine, team_id, "member03@example.com")
    with session_scope(engine) as db:
        row = db.scalar(select(TeamMembership).where(TeamMembership.removed_by_id.is_not(None)))
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        assert row.removed_by_id == boss.id and row.removed_by_role == "supervisor"
        assert row.left_at is not None and not row.checkin_alerts and not row.share_levels
        events = db.scalars(select(TeamEvent.event).where(TeamEvent.event == "removed")).all()
        assert events == ["removed"]
        assert memberships.active_members(db, db.get(Team, uuid.UUID(team_id))) == 5


def test_the_reply_is_the_same_whether_or_not_the_address_was_a_member(
    client,
    engine,
    team_id,
    outbox,
):
    """An unknown address, someone outside the team, someone who already left and a member all
    get the same status and body: the supervisor cannot learn who joined from it."""
    with session_scope(engine) as db:
        db.add(User(email="outsider@example.com", status="approved"))
    answers = [
        remove(client, engine, team_id, "nobody@example.com"),
        remove(client, engine, team_id, "outsider@example.com"),
        remove(client, engine, team_id, "member04@example.com"),
        remove(client, engine, team_id, "member04@example.com"),  # already gone
    ]
    assert {(a.status_code, a.text) for a in answers} == {(202, answers[0].text)}
    assert answers[0].json() == {"message": REPLY}
    assert [email.to for email in outbox.sent] == ["member04@example.com"]


def test_the_person_removed_is_told_by_role_that_their_data_stays_theirs(
    client,
    engine,
    team_id,
    outbox,
):
    remove(client, engine, team_id, "member02@example.com", by="hr@example.com")
    [email] = outbox.sent
    assert email.to == "member02@example.com"
    assert "its HR contact" in email.text and "Design" in email.subject
    assert "nothing was deleted" in email.text and "join again" in email.text
    assert "boss@example.com" not in email.text and "hr@example.com" not in email.text


def test_hr_may_remove_and_is_recorded_as_hr(client, engine, team_id, outbox):
    assert (
        remove(client, engine, team_id, "member01@example.com", by="hr@example.com").status_code
        == 202
    )
    with session_scope(engine) as db:
        row = db.scalar(select(TeamMembership).where(TeamMembership.removed_by_id.is_not(None)))
        assert row.removed_by_role == "hr"


def test_members_and_strangers_cannot_remove_anyone(client, engine, team_id, outbox):
    with session_scope(engine) as db:
        db.add(User(email="other.boss@example.com", status="approved", role="supervisor"))
    for who in ("member00@example.com", "other.boss@example.com"):
        response = remove(client, engine, team_id, "member03@example.com", by=who)
        assert response.status_code == 404  # as unknown as a team that does not exist
    assert active(engine, team_id, "member03@example.com") and outbox.sent == []
    boss = signed_in(client, engine, "boss@example.com")
    missing = client.post(
        f"/teams/{uuid.uuid4()}/removals", headers=boss, json={"email": "member03@example.com"}
    )
    assert missing.status_code == 404
    assert client.post(f"/teams/{team_id}/removals", json={"email": "a@b.co"}).status_code == 401


def test_a_malformed_address_is_refused(client, engine, team_id, outbox):
    assert remove(client, engine, team_id, "not an address").status_code == 422


def test_a_removal_goes_through_even_when_the_email_cannot(client, engine, team_id):
    client.app.dependency_overrides[checkins.get_mailer] = lambda: Outbox(fail=True)
    checkins.removal_throttle._failures.clear()
    response = remove(client, engine, team_id, "member05@example.com")
    assert response.status_code == 202 and response.json() == {"message": REPLY}
    assert not active(engine, team_id, "member05@example.com")


def test_requests_are_capped_so_addresses_cannot_be_tried_in_bulk(
    client,
    engine,
    team_id,
    outbox,
):
    codes = [
        remove(client, engine, team_id, f"guess{i}@example.com").status_code for i in range(11)
    ]
    assert codes[:10] == [202] * 10 and codes[10] == 429


def test_a_waiting_check_in_is_withdrawn_at_once(client, engine, team_id, outbox):
    assert raise_now(engine, team_id) == 1  # member 0's alert waits
    remove(client, engine, team_id, "member00@example.com", by="hr@example.com")
    with session_scope(engine) as db:
        alert = db.scalar(select(CheckinAlert))
        assert alert.status == "withdrawn"


def test_someone_removed_is_no_longer_counted_as_not_syncing(engine, team_id):
    later = NOW + timedelta(days=10)  # nobody synced after NOW, so all six went quiet
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        before = disconnects.check(db, team, later)[0].total
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        assert memberships.remove(db, team, boss, "supervisor", "member03@example.com", NOW)
        assert disconnects.check(db, team, later)[0].total == before - 1
        assert memberships.remove(db, team, boss, "supervisor", "member03@example.com", NOW) is None


def test_hr_lists_only_their_own_teams(client, engine, team_id, outbox):
    hr = signed_in(client, engine, "hr@example.com")
    assert client.get("/hr/teams", headers=hr).json() == [{"id": team_id, "name": "Design"}]
    boss = signed_in(client, engine, "boss@example.com")
    assert client.get("/hr/teams", headers=boss).json() == []

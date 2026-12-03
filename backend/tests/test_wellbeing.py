# ruff: noqa: F811
"""Synthetic WHO-5 scoring, privacy, consent and membership boundaries."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from test_team_pulse import NOW, TODAY, engine, team_of  # noqa: F401

from app.db.models import Team, TeamMembership, User, WellbeingResponse
from app.db.session import session_scope
from app.harness.tools import HarnessError, team_surveys
from app.teams import wellbeing


def test_scoring_and_minimum_with_one_response_per_member(engine):
    team_id, people = team_of(engine, 5)
    week = wellbeing.round_of(TODAY)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        for i, person in enumerate(people):
            member = wellbeing.membership(db, person, team.id)
            wellbeing.save(db, member, TODAY, [i] * 5, wellbeing.CONSENT)
            result = wellbeing.aggregate(db, team, week, TODAY)
            assert result["evidence"]["sufficient"] == (i == 4)
            if i < 4:
                assert result["evidence"]["stats"]["mean_score"] is None
                assert result["evidence"]["stats"]["recall_span"] is None
        assert result["evidence"]["stats"]["mean_score"] == 40
        member = wellbeing.membership(db, people[0], team.id)
        wellbeing.save(db, member, TODAY + timedelta(days=1), [5] * 5, wellbeing.CONSENT)
        assert db.get(WellbeingResponse, (member.id, week.start)).completed_on == TODAY
        assert wellbeing.aggregate(db, team, week, TODAY)["evidence"]["n"] == 5
        wellbeing.withdraw(db, member, TODAY)
        assert not wellbeing.aggregate(db, team, week, TODAY)["evidence"]["sufficient"]


@pytest.mark.parametrize(
    "answers,consent",
    [
        ([0] * 4, "who5-v1"),
        ([True] * 5, "who5-v1"),
        ([6] * 5, "who5-v1"),
        ([-1] * 5, "who5-v1"),
        ([1.0] * 5, "who5-v1"),
        ([1] * 5, "old"),
    ],
)
def test_invalid_or_unconsented_answers_are_rejected(engine, answers, consent):
    team_id, people = team_of(engine, 1)
    with session_scope(engine) as db:
        member = wellbeing.membership(db, people[0], uuid.UUID(team_id))
        with pytest.raises(ValueError):
            wellbeing.save(db, member, TODAY, answers, consent)


def test_only_current_members_and_own_supervisor(engine):
    team_id, people = team_of(engine, 5)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        for person in people:
            member = wellbeing.membership(db, person, team.id)
            wellbeing.save(db, member, TODAY, [5] * 5, wellbeing.CONSENT)
        boss = db.get(User, team.supervisor_id)
        result = team_surveys(db, boss, team_id, TODAY, TODAY.isoformat())
        assert result["who5"]["evidence"]["stats"]["mean_score"] == 100
        assert all(str(person) not in str(result) for person in people)
        for role in ("member", "hr", "supervisor"):
            outsider = User(email=f"{role}@example.com", role=role)
            db.add(outsider)
            db.flush()
            with pytest.raises(HarnessError):
                team_surveys(db, outsider, team_id, TODAY)
        member = wellbeing.membership(db, people[0], team.id)
        member.left_at = NOW
        db.flush()
        assert not wellbeing.aggregate(db, team, wellbeing.round_of(TODAY), TODAY)["evidence"][
            "sufficient"
        ]
        with pytest.raises(ValueError):
            wellbeing.membership(db, people[0], team.id)
        # A new membership does not reuse an old membership's answers.
        new = TeamMembership(team_id=team.id, user_id=people[0], consent_version="teams-v2")
        db.add(new)
        db.flush()
        assert wellbeing.form(db, new, TODAY)["answers"] is None
        assert (
            db.scalar(select(WellbeingResponse).where(WellbeingResponse.membership_id == new.id))
            is None
        )


def test_member_form_and_shared_app_mcp_contract(engine):
    from fastapi.testclient import TestClient
    from test_team_pulse import PASSWORD

    from app.api import auth
    from app.api.main import create_app
    from app.auth import accounts

    team_id, people = team_of(engine, 5)
    app = create_app()

    def db():
        with session_scope(engine) as session:
            yield session

    app.dependency_overrides[auth.get_db] = db
    app.dependency_overrides[auth.now] = lambda: NOW
    client = TestClient(app)

    def sign_in(email):
        with session_scope(engine) as session:
            user = session.scalar(select(User).where(User.email == email))
            accounts.set_password(session, user, PASSWORD)
        reply = client.post("/auth/login", json={"email": email, "password": PASSWORD})
        return {"Authorization": f"Bearer {reply.json()['token']}"}

    member = sign_in("member00@example.com")
    form = client.get(f"/teams/{team_id}/who5/mine", headers=member).json()
    assert len(form["questions"]) == 5 and len(form["scale"]) == 6
    assert form["recall"]["end"] == TODAY.isoformat()
    path = f"/teams/{team_id}/who5/mine"
    body = {
        "answers": [5] * 5,
        "consentVersion": form["consentVersion"],
        "roundStart": form["round"]["start"],
    }
    assert client.put(path, json=body, headers=member).status_code == 200
    assert client.put(path, json=body | {"answers": [True] * 5}, headers=member).status_code == 422
    assert (
        client.put(path, json=body | {"roundStart": "2020-01-01"}, headers=member).status_code
        == 422
    )
    assert client.get(f"/teams/{team_id}/surveys", headers=member).status_code == 403
    boss = sign_in("boss@example.com")
    assert client.get(path, headers=boss).status_code == 404
    with session_scope(engine) as session:
        team = session.get(Team, uuid.UUID(team_id))
        for person in people[1:]:
            wellbeing.save(
                session,
                wellbeing.membership(session, person, team.id),
                TODAY,
                [5] * 5,
                wellbeing.CONSENT,
            )
        expected = team_surveys(
            session, session.get(User, team.supervisor_id), team_id, TODAY, TODAY.isoformat()
        )
    response = client.get(f"/teams/{team_id}/surveys?week={TODAY}", headers=boss).json()
    expected_who5 = expected["who5"]
    expected_who5["recallDays"] = expected_who5.pop("recall_days")
    assert response["who5"] == expected_who5
    assert response["who5"]["evidence"]["stats"]["mean_score"] == 100
    assert client.delete(path, headers=member).status_code == 204
    sharing = f"/teams/{team_id}/assistant-alert-sharing"
    assert client.get(sharing, headers=member).json()["enabled"] is False
    assert client.put(sharing, headers=member, json={"enabled": True}).status_code == 422
    assert (
        client.put(
            sharing,
            headers=member,
            json={"enabled": True, "consentVersion": "supervisor-assistant-v1"},
        ).status_code
        == 422
    )
    assert client.put(sharing, headers=member, json={"enabled": False}).json()["enabled"] is False


def test_account_deletion_cascades_survey_and_assistant_sharing(engine):
    from app.auth.deletion import delete_account
    from app.db.models import SupervisorAlertSharing
    from app.teams import assistant_alerts

    team_id, people = team_of(engine, 1)
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
    with session_scope(engine) as db:
        member = wellbeing.membership(db, people[0], uuid.UUID(team_id))
        wellbeing.save(db, member, TODAY, [4] * 5, wellbeing.CONSENT)
        db.add(
            SupervisorAlertSharing(
                membership_id=member.id, consent_version=assistant_alerts.CONSENT
            )
        )
        db.flush()
        assert assistant_alerts.setting(db, member)["enabled"] is False
        member_id = member.id
        delete_account(db, db.get(User, people[0]))
        assert db.get(SupervisorAlertSharing, member_id) is None
        assert db.get(WellbeingResponse, (member_id, wellbeing.round_of(TODAY).start)) is None

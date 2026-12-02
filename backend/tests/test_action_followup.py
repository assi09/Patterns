# ruff: noqa: F811
"""Fixed dates and synthetic hand-computed changes; feedback never proves causality."""

import uuid
from datetime import timedelta

import pandas as pd
import pytest
from sqlalchemy import func, select
from test_team_pulse import NOW, TODAY, engine, team_of  # noqa: F401

from app.db.daily import save_daily
from app.db.models import (
    ActionFeedback,
    ActionObservation,
    Notification,
    Team,
    TeamAction,
    User,
)
from app.db.session import session_scope
from app.harness.tools import HarnessError, team_action_followup
from app.teams import followup, reports, wellbeing


def make_action(db, team_id):
    action = TeamAction(
        team_id=uuid.UUID(team_id),
        kind="challenge",
        title="Made-up change",
        body="Synthetic fixture",
        starts_on=TODAY,
        ends_on=TODAY + timedelta(days=13),
        status="approved",
    )
    db.add(action)
    followup.configure(db, action)
    return action


def test_fixed_windows_five_changes_and_notification_once(engine):
    team_id, people = team_of(engine, 5)
    with session_scope(engine) as db:
        action = make_action(db, team_id)
        observation = db.get(ActionObservation, action.id)
        assert (observation.start, observation.end) == (
            TODAY + timedelta(days=1),
            TODAY + timedelta(days=7),
        )
        assert (observation.baseline_start, observation.baseline_end) == (
            TODAY - timedelta(days=28),
            TODAY - timedelta(days=1),
        )
        index = pd.date_range(observation.baseline_start, observation.end)
        for person in people:
            frame = pd.DataFrame(
                {
                    "hrv_ms": 40.0,
                    "resting_hr": 60.0,
                    "sleep_minutes": 420.0,
                    "respiratory_rate": 15.0,
                    "steps": 8000.0,
                    "wear_minutes": 1440.0,
                },
                index=index,
            )
            # The action start day is excluded from both windows.
            frame.loc[str(TODAY)] = 999999.0
            for metric, delta in [
                ("hrv_ms", 6),
                ("resting_hr", -2),
                ("sleep_minutes", 30),
                ("respiratory_rate", -0.5),
                ("steps", 1000),
            ]:
                frame.loc[str(observation.start) :, metric] += delta
            save_daily(db, person, reports.SOURCE, frame)
        assert followup.result(db, action, observation.end)["state"] == "observing"
        result = followup.result(db, action, observation.end + timedelta(days=1))
        assert [e["stats"]["median_change"] for e in result["figures"]] == [6, -2, 30, -0.5, 1000]
        assert all(e["n"] == 5 and "p_value" not in e["stats"] for e in result["figures"])
        original = result["observation"]
        action.ends_on += timedelta(days=30)
        assert (
            followup.result(db, action, observation.end + timedelta(days=1))["observation"]
            == original
        )
        end = NOW + timedelta(days=8)
        assert followup.notify_ready(db, end, lambda _: "UTC") == 1
        assert followup.notify_ready(db, end, lambda _: "UTC") == 0
        assert db.scalar(select(func.count()).select_from(Notification)) == 1
        team = db.get(Team, action.team_id)
        boss = db.get(User, team.supervisor_id)
        assert (
            team_action_followup(db, boss, team_id, str(action.id), end.date())["figures"]
            == result["figures"]
        )
        with pytest.raises(HarnessError):
            team_action_followup(db, db.get(User, people[0]), team_id, str(action.id), end.date())


def test_helpfulness_distinct_ratings_unsure_and_leaving(engine):
    team_id, people = team_of(engine, 6)
    with session_scope(engine) as db:
        action = make_action(db, team_id)
        observation = db.get(ActionObservation, action.id)
        for i, person in enumerate(people):
            member = wellbeing.membership(db, person, action.team_id)
            with pytest.raises(ValueError):
                followup.save_feedback(db, member, action, TODAY, 5, followup.CONSENT)
            followup.save_feedback(
                db,
                member,
                action,
                TODAY + timedelta(days=8),
                None if i == 5 else i,
                followup.CONSENT,
            )
        evidence = followup.feedback(db, action, observation)
        assert evidence.n == 5 and evidence.stats["mean"] == 2
        member = wellbeing.membership(db, people[0], action.team_id)
        followup.save_feedback(db, member, action, TODAY + timedelta(days=8), 5, followup.CONSENT)
        assert followup.feedback(db, action, observation).n == 5
        member.left_at = NOW + timedelta(days=9)
        db.flush()
        assert followup.feedback(db, action, observation).stats["mean"] is None
        assert db.scalar(select(func.count()).select_from(ActionFeedback)) == 6


def test_legacy_dates_are_not_invented(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        action = TeamAction(
            team_id=uuid.UUID(team_id),
            kind="challenge",
            title="Historical",
            body="Made-up",
            starts_on=TODAY,
            ends_on=TODAY,
        )
        db.add(action)
        db.flush()
        assert followup.result(db, action, TODAY)["state"] == "not_configured"


def test_declined_action_never_appears_as_waiting_or_measured(engine):
    team_id, _ = team_of(engine, 1)
    with session_scope(engine) as db:
        action = make_action(db, team_id)
        action.status = "declined"
        result = followup.result(db, action, TODAY + timedelta(days=8))
        assert result["state"] == "declined" and result["figures"] == []
        assert followup.notify_ready(db, NOW + timedelta(days=8), lambda _: "UTC") == 0

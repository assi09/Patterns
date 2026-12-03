"""Five descriptive changes after an action. No causal verdict or significance tests."""

import hashlib
import uuid
from collections.abc import Callable
from datetime import date, datetime, timedelta
from statistics import mean, median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.evidence import Evidence, Window
from app.analysis.team import MIN_BASELINE_DAYS, MIN_MEMBERS, MIN_WEEK_DAYS, prepare
from app.db.daily import load_daily
from app.db.models import (
    ActionFeedback,
    ActionObservation,
    Notification,
    Team,
    TeamAction,
    TeamMembership,
    User,
)
from app.teams import reports

METRICS = (
    ("hrv_ms", "ms"),
    ("resting_hr", "bpm"),
    ("sleep_minutes", "min"),
    ("respiratory_rate", "/min"),
    ("steps", "steps"),
)
CONSENT = "action-feedback-v1"
QUESTION = "How helpful did you find this change?"
SHARING = (
    "Optional: supervisor-only team averages in Patterns and connected assistants, "
    "from at least five ratings. No individual answers or participation list. HR has no access."
)


def configure(db: Session, action: TeamAction) -> None:
    """Called when recording a new dated action, never retrospectively on old actions."""
    if action.starts_on is None or action.kind != "challenge":
        return
    db.flush()
    if db.get(ActionObservation, action.id) is not None:
        return
    day = action.starts_on
    db.add(
        ActionObservation(
            action_id=action.id,
            start=day + timedelta(days=1),
            end=day + timedelta(days=7),
            baseline_start=day - timedelta(days=28),
            baseline_end=day - timedelta(days=1),
        )
    )
    db.flush()


def schedule(db: Session, action: TeamAction) -> dict | None:
    """The dates actually stored when recording, including for pending actions."""
    observation = db.get(ActionObservation, action.id)
    if observation is None:
        return None
    return {
        "observation": {"start": observation.start.isoformat(), "end": observation.end.isoformat()},
        "baseline": {
            "start": observation.baseline_start.isoformat(),
            "end": observation.baseline_end.isoformat(),
        },
    }


def _members(db: Session, action: TeamAction) -> list[TeamMembership]:
    return list(
        db.scalars(
            select(TeamMembership).where(
                TeamMembership.team_id == action.team_id, TeamMembership.left_at.is_(None)
            )
        )
    )


def feedback(db: Session, action: TeamAction, observation: ActionObservation) -> Evidence:
    eligible = [m.id for m in _members(db, action) if m.joined_at.date() <= action.starts_on]
    ratings = list(
        db.scalars(
            select(ActionFeedback.rating).where(
                ActionFeedback.action_id == action.id,
                ActionFeedback.membership_id.in_(eligible),
                ActionFeedback.consent_version == CONSENT,
                ActionFeedback.rating.is_not(None),
            )
        )
    )
    stats = {
        "question": QUESTION,
        "mean": round(mean(ratings), 2) if len(ratings) >= MIN_MEMBERS else None,
        "minimum_members": MIN_MEMBERS,
        "scale": "0–5",
        "descriptive": True,
    }
    return _evidence(action.id, "action_helpfulness", (), observation, len(ratings), stats)


def _evidence(
    action_id: uuid.UUID,
    tool: str,
    metrics: tuple[str, ...],
    observation: ActionObservation,
    n: int,
    stats: dict,
) -> Evidence:
    identity = hashlib.sha256(f"{action_id}:{tool}:{metrics}:{n}:{stats}".encode()).hexdigest()[:12]
    return Evidence(
        id=identity,
        tool=tool,
        metrics=metrics,
        windows=(
            Window(start=observation.start, end=observation.end),
            Window(start=observation.baseline_start, end=observation.baseline_end),
        ),
        n=n,
        sufficient=n >= MIN_MEMBERS,
        stats=stats,
    )


def result(db: Session, action: TeamAction, today: date) -> dict:
    observation = db.get(ActionObservation, action.id)
    if observation is None:
        return {
            "state": "not_configured",
            "figures": [],
            "helpfulness": None,
            "note": "No fixed observation dates were configured. Approval or waiting does not "
            "create them retrospectively. Whether the team tried the action is separate.",
        }
    dates = {
        "observation": {"start": observation.start.isoformat(), "end": observation.end.isoformat()},
        "baseline": {
            "start": observation.baseline_start.isoformat(),
            "end": observation.baseline_end.isoformat(),
        },
    }
    if action.status != "approved" or today <= observation.end:
        return dates | {
            "state": (
                "declined"
                if action.status == "declined"
                else "awaiting_confirmation"
                if action.status != "approved"
                else "observing"
            ),
            "figures": [],
            "helpfulness": None,
        }
    frames = []
    for member in _members(db, action):
        if member.joined_at.date() > action.starts_on:
            continue
        frame = load_daily(
            db,
            member.user_id,
            reports.SOURCE,
            observation.baseline_start,
            observation.end + timedelta(days=1),
        )
        if not frame.empty:
            frames.append(prepare(frame))
    figures = []
    for metric, unit in METRICS:
        changes = []
        for frame in frames:
            if metric not in frame:
                continue
            before = frame.loc[
                str(observation.baseline_start) : str(observation.baseline_end), metric
            ].dropna()
            after = frame.loc[str(observation.start) : str(observation.end), metric].dropna()
            if len(before) >= MIN_BASELINE_DAYS and len(after) >= MIN_WEEK_DAYS:
                changes.append(float(after.mean() - before.mean()))
        stats = {
            "median_change": round(median(changes), 2) if len(changes) >= MIN_MEMBERS else None,
            "unit": unit,
            "minimum_members": MIN_MEMBERS,
            "descriptive": True,
        }
        figures.append(
            _evidence(
                action.id, "action_followup", (metric,), observation, len(changes), stats
            ).model_dump(mode="json")
        )
    return dates | {
        "state": "ready",
        "figures": figures,
        "helpfulness": feedback(db, action, observation).model_dump(mode="json"),
        "note": (
            "Measured changes after the action, not evidence that it caused them. "
            "Figures reflect currently shared data. The observation dates are fixed: re-reading "
            "after the action ends never extends the window. No significance test is provided; "
            "do not call these changes real, not real, effective or ineffective."
        ),
    }


def save_feedback(
    db: Session,
    member: TeamMembership,
    action: TeamAction,
    today: date,
    rating: int | None,
    consent: str,
) -> None:
    observation = db.get(ActionObservation, action.id)
    if (
        member.team_id != action.team_id
        or member.left_at is not None
        or observation is None
        or member.joined_at.date() > action.starts_on
        or today <= observation.end
        or action.status != "approved"
    ):
        raise ValueError("This action is not ready for your feedback.")
    if consent != CONSENT or (
        rating is not None and (type(rating) is not int or not 0 <= rating <= 5)
    ):
        raise ValueError("Agree to sharing and choose 0–5, or did not experience / unsure.")
    row = db.get(ActionFeedback, (action.id, member.id))
    if row is None:
        db.add(
            ActionFeedback(
                action_id=action.id, membership_id=member.id, rating=rating, consent_version=consent
            )
        )
    else:
        row.rating = rating
    db.flush()


def notify_ready(db: Session, now: datetime, timezone: Callable[[User], str]) -> int:
    """Claim each notification once in the same transaction as its inbox entry."""
    from zoneinfo import ZoneInfo

    count = 0
    rows = db.scalars(
        select(ActionObservation)
        .where(ActionObservation.notified_at.is_(None))
        .with_for_update(skip_locked=True)
    )
    for observation in rows:
        action = db.get(TeamAction, observation.action_id)
        team = db.get(Team, action.team_id)
        supervisor = db.get(User, team.supervisor_id)
        today = now.astimezone(ZoneInfo(timezone(supervisor))).date()
        if action.status != "approved" or today <= observation.end:
            continue
        observation.notified_at = now
        db.add(
            Notification(
                user_id=team.supervisor_id,
                kind="team_followup",
                title="Action follow-up ready",
                body=(
                    "The seven-day observation period has finished. Open the team action for its "
                    "five measured changes and voluntary feedback."
                ),
                link="/team",
                created_at=now,
            )
        )
        count += 1
    db.flush()
    return count

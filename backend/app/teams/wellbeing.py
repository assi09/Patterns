"""Weekly collection of WHO-5, retaining its two-week recall and official scoring.

Questionnaire: © WHO 2024, CC BY-NC-SA 3.0 IGO. See docs/who5.md.
Only the respondent's own answers or a supervisor's k>=5 aggregate leave this module.
"""

import hashlib
import uuid
from datetime import date, timedelta
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.evidence import Evidence, Window
from app.analysis.team import MIN_MEMBERS
from app.db.models import Team, TeamMembership, WellbeingResponse

SOURCE = "https://www.who.int/publications/m/item/who-ucn-msd-mhe-2024.01"
CONSENT = "who5-v1"
INSTRUCTION = (
    "Please indicate for each of the five statements which is closest to how you have been "
    "feeling over the last two weeks. Notice that higher numbers mean better well-being."
)
QUESTIONS = (
    "I have felt cheerful and in good spirits",
    "I have felt calm and relaxed",
    "I have felt active and vigorous",
    "I woke up feeling fresh and rested",
    "My daily life has been filled with things that interest me",
)
SCALE = (
    "At no time",
    "Some of the time",
    "Less than half of the time",
    "More than half of the time",
    "Most of the time",
    "All of the time",
)
SHARING = (
    "Optional: share this response in team averages with your supervisor, in Patterns and "
    "through connected assistants. A figure needs at least five distinct respondents. "
    "Your supervisor never receives your individual answers or who answered. HR has no access."
)


def round_of(day: date) -> Window:
    start = day - timedelta(days=day.weekday())
    return Window(start=start, end=start + timedelta(days=6))


def membership(db: Session, user_id: uuid.UUID, team_id: uuid.UUID) -> TeamMembership:
    row = db.scalar(
        select(TeamMembership).where(
            TeamMembership.user_id == user_id,
            TeamMembership.team_id == team_id,
            TeamMembership.left_at.is_(None),
        )
    )
    if row is None:
        raise ValueError("Only current team members can answer this survey.")
    return row


def form(db: Session, member: TeamMembership, today: date) -> dict:
    week = round_of(today)
    response = db.get(WellbeingResponse, (member.id, week.start))
    completed = response.completed_on if response else today
    return {
        "team_id": str(member.team_id),
        "round": week.model_dump(mode="json"),
        "recall": Window(start=completed - timedelta(days=13), end=completed).model_dump(
            mode="json"
        ),
        "instruction": INSTRUCTION,
        "questions": list(QUESTIONS),
        "scale": list(SCALE),
        "source": SOURCE,
        "sharing": SHARING,
        "consent_version": CONSENT,
        "answers": response.answers if response else None,
    }


def save(
    db: Session, member: TeamMembership, today: date, answers: list[int], consent: str
) -> None:
    if consent != CONSENT:
        raise ValueError("Agree to the displayed survey sharing wording before submitting.")
    if len(answers) != 5 or any(type(n) is not int or not 0 <= n <= 5 for n in answers):
        raise ValueError("Answer all five statements with whole numbers from 0 to 5.")
    week = round_of(today)
    response = db.get(WellbeingResponse, (member.id, week.start))
    if response is None:
        response = WellbeingResponse(
            membership_id=member.id,
            round_start=week.start,
            completed_on=today,
            answers=list(answers),
            score=4 * sum(answers),
            consent_version=consent,
        )
        db.add(response)
    else:
        # Editing does not change the dated recall period the person originally answered.
        response.answers, response.score = list(answers), 4 * sum(answers)
    db.flush()


def withdraw(db: Session, member: TeamMembership, today: date) -> None:
    response = db.get(WellbeingResponse, (member.id, round_of(today).start))
    if response:
        db.delete(response)
        db.flush()


def aggregate(db: Session, team: Team, week: Window, today: date) -> dict:
    rows = db.scalars(
        select(WellbeingResponse)
        .join(TeamMembership)
        .where(
            TeamMembership.team_id == team.id,
            TeamMembership.left_at.is_(None),
            WellbeingResponse.round_start == week.start,
            WellbeingResponse.consent_version == CONSENT,
        )
    ).all()
    enough = len(rows) >= MIN_MEMBERS
    score = round(mean(r.score for r in rows), 2) if enough else None
    # Counts remain visible; recall dates and values are suppressed below the minimum.
    recall = (
        Window(
            start=min(r.completed_on for r in rows) - timedelta(days=13),
            end=max(r.completed_on for r in rows),
        ).model_dump(mode="json")
        if enough
        else None
    )
    stats = {
        "mean_score": score,
        "scale": "0–100",
        "respondents": len(rows),
        "minimum_members": MIN_MEMBERS,
        "recall_span": recall,
        "descriptive": True,
    }
    identity = hashlib.sha256(f"{team.id}:{week.start}:{stats}".encode()).hexdigest()[:12]
    evidence = Evidence(
        id=identity,
        tool="team_who5",
        metrics=(),
        windows=(week,),
        n=len(rows),
        sufficient=enough,
        stats=stats,
    )
    return {
        "collection": week.model_dump(mode="json"),
        "partial": week.end >= today,
        "recall_days": 14,
        "source": SOURCE,
        "evidence": evidence.model_dump(mode="json"),
        "note": (
            "Weekly collection rounds overlap in two-week recall; they are not independent "
            "weekly measurements. This is general reported well-being, not an action outcome. "
            "The returned recall span uses actual completion dates, not the collection week's "
            "start or end. Do not invent a future round's recall dates."
        ),
    }

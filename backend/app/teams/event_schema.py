"""A team event as fields, and the only words about it that ever leave the app (#246).

An event is a type from a fixed menu, its dates and its state. Every reader other than the
supervisor's own screen (the team agent's model, the weekly report and its email, MCP and the
history of cases) gets the wording written here from those fields, never typed text. So nothing
needs to judge what a supervisor wrote, and nothing about who is in the team decides whether an
event is accepted: the same fields are accepted or refused for every team.

The supervisor may add a private memo in the app. It is stored for them alone, shown on their
screen, and read by nothing else; notes written before 2026-12-04 keep their words that way.
"""

import unicodedata
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import EVENT_CATEGORIES

EventType = Literal[EVENT_CATEGORIES]

# What each type is called; "holiday" is a team-wide day off (a public holiday, an office
# closure), never one person's leave, which has no type.
NAMES = {
    "deadline": "Team deadline",
    "launch": "Launch",
    "travel": "Team travel",
    "holiday": "Team holiday",
    "reorganisation": "Team reorganisation",
    "onboarding": "Team onboarding",
    "offsite": "Team offsite",
    "workshop": "Team workshop",
    "other": "Team event",
}
assert set(NAMES) == set(EVENT_CATEGORIES)  # a new type needs its name here
MEMO_LENGTH = 300


def event_name(category: str | None) -> str:
    """The type's name; an older note without a type, or a type since retired, is a team event."""
    return NAMES.get(category or "other", NAMES["other"])


def event_dates(start: date | None, end: date | None) -> str:
    """ "Dec 3", "Dec 1 to 2", "Nov 30 to Dec 2", or nothing when there are no dates."""
    if start is None:
        return ""
    if end is None or end == start:
        return f"{start:%b} {start.day}"
    if (end.year, end.month) == (start.year, start.month):
        return f"{start:%b} {start.day} to {end.day}"
    return f"{start:%b} {start.day} to {end:%b} {end.day}"


def event_label(
    category: str | None, start: date | None, end: date | None, lifecycle: str = "active"
) -> str:
    """ "Team offsite, Dec 1 to 2", with "(cancelled)" when it was called off."""
    when = event_dates(start, end)
    label = f"{event_name(category)}, {when}" if when else event_name(category)
    return f"{label} (cancelled)" if lifecycle == "cancelled" else label


def plain_memo(value: str | None) -> str | None:
    """One line of plain text, or None when empty. Control characters are refused: PostgreSQL
    refuses NUL in JSON, and terminal escapes could rewrite the screen that shows it."""
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if any(unicodedata.category(ch).startswith("C") for ch in cleaned):
        raise ValueError("A memo is plain text, without control characters.")
    return cleaned or None


class TeamEventIn(BaseModel):
    """A team event an assistant may propose: its type and dates, nothing typed. Extra fields
    (the free `title` of older clients) are refused, not dropped, so nothing is silently lost."""

    model_config = ConfigDict(extra="forbid")

    category: EventType = Field(
        description="What kind of team event: "
        + ", ".join(EVENT_CATEGORIES)
        + '. "holiday" is a team-wide day off; "other" for a team event that fits none.'
    )
    starts_on: date
    ends_on: date | None = None


def held_event(payload: dict) -> dict:
    """A held submission's event without the free title older clients sent: an event approved
    after this change keeps its type and dates, and its old words are not kept."""
    event = {k: v for k, v in payload.items() if k != "title"}
    event.setdefault("category", "other")
    if event["category"] is None:
        event["category"] = "other"
    return event

"""Versioned event changes, reviewed in the app before applying."""

from datetime import date, datetime
from types import SimpleNamespace
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Team, TeamNote
from app.teams.event_schema import TeamEventIn


class EventChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: str = Field(
        min_length=1, max_length=64, description="Stable event_id from team_events."
    )
    revision: int = Field(
        ge=0,
        strict=True,
        description="Exact revision returned by team_events, never a guess. "
        "A mismatch proves no edit history.",
    )
    operation: Literal["edit", "cancel", "reschedule", "delete"]
    replacement: TeamEventIn | None = None

    @model_validator(mode="after")
    def validate_replacement(self) -> Self:
        if self.operation in ("edit", "reschedule"):
            if self.replacement is None:
                raise ValueError("Edit and reschedule need the complete replacement event.")
            event = self.replacement
            if event.ends_on and event.ends_on < event.starts_on:
                raise ValueError("The event ends before it starts.")
        elif self.replacement is not None:
            raise ValueError("Cancel and delete do not accept replacement data.")
        return self


def find(db: Session, team: Team, event_id: str, lock: bool = False) -> TeamNote:
    import uuid

    try:
        key = uuid.UUID(event_id)
    except ValueError:
        raise ValueError("No such team event.") from None
    query = select(TeamNote).where(TeamNote.id == key, TeamNote.team_id == team.id)
    note = db.scalar(
        query.with_for_update().execution_options(populate_existing=True) if lock else query
    )
    if note is None or note.lifecycle == "archived":
        raise ValueError("No such active team event.")
    return note


def apply(db: Session, team: Team, change: EventChange, now: datetime) -> None:
    from app.teams.agent import _unsafe

    note = find(db, team, change.event_id, lock=True)
    if len(note.revisions) != change.revision:
        raise ValueError("The event changed since this request. Reload and submit a new request.")
    snapshot = {
        "text": note.text,
        "starts_on": str(note.starts_on) if note.starts_on else None,
        "ends_on": str(note.ends_on) if note.ends_on else None,
        "category": note.category,
        "lifecycle": note.lifecycle,
        "operation": change.operation,
        "changed_at": now.isoformat(),
    }
    if change.replacement:
        event = change.replacement.model_dump(mode="json")
        if problem := _unsafe(event["title"], note=True):
            raise ValueError(f"Not saved: {problem}")
        note.text, note.category = event["title"], event.get("category")
        note.starts_on = date.fromisoformat(event["starts_on"])
        note.ends_on = date.fromisoformat(event["ends_on"]) if event.get("ends_on") else None
        note.lifecycle = "active"
    else:
        # Delete removes it from current views while keeping referenced decision history.
        note.lifecycle = "archived" if change.operation == "delete" else "cancelled"
    note.revisions = [*note.revisions, snapshot]
    db.flush()


def as_known(note: TeamNote, day: date) -> SimpleNamespace:
    """A read-only projection: later edits never rewrite historical MCP date answers."""
    fields = {
        "id": note.id,
        "team_id": note.team_id,
        "created_at": note.created_at,
        "text": note.text,
        "category": note.category,
        "starts_on": note.starts_on,
        "ends_on": note.ends_on,
        "lifecycle": note.lifecycle,
        "revisions": note.revisions,
    }
    for index, revision in enumerate(note.revisions):
        if datetime.fromisoformat(revision["changed_at"]).date() > day:
            fields.update({k: revision[k] for k in ("text", "category", "lifecycle")})
            fields["starts_on"] = (
                date.fromisoformat(revision["starts_on"]) if revision["starts_on"] else None
            )
            fields["ends_on"] = (
                date.fromisoformat(revision["ends_on"]) if revision["ends_on"] else None
            )
            fields["revisions"] = note.revisions[:index]
            break
    return SimpleNamespace(**fields)

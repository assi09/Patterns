"""The shared, fully described event input for creation and revision requests."""

import unicodedata
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.models import EVENT_CATEGORIES


class TeamEventIn(BaseModel):
    """A team event the harness knows of (a launch, a deadline), for the supervisor's notes."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    starts_on: date
    ends_on: date | None = None
    # Optional: "other" for a known event that fits none; left out when there is no category.
    category: Literal[EVENT_CATEGORIES] | None = None

    @field_validator("title")
    @classmethod
    def _plain(cls, value: str) -> str:
        cleaned = " ".join(value.split())  # one line, kept as data
        if not cleaned:
            raise ValueError("A title is needed.")
        # Control characters (NUL, terminal escapes) are not text: PostgreSQL refuses NUL in JSON,
        # and escapes could rewrite a screen that shows the title.
        if any(unicodedata.category(ch).startswith("C") for ch in cleaned):
            raise ValueError("A title is plain text, without control characters.")
        return cleaned

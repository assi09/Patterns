"""Database tables. Only what is settled lives here; later features add tables by migration.

Every table that holds a person's data has a `user_id`, and every query filters on it.
Types are portable so the tests can run on SQLite while development and deployment use Postgres.
"""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    text,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.agent.facts import FACT_KINDS

# Where a day's numbers came from. A history is read from one source only: the legacy export's
# sleep comes from an older algorithm than the API's, so mixing them would fake a change.
# google_calendar holds daily meeting counts only, never events (app/sync/calendar.py).
SOURCES = ("google_health", "takeout", "google_calendar", "harness_calendar")
SYNC_STATUSES = ("running", "succeeded", "failed")
CHAT_ROLES = ("user", "assistant")
# A person's or a supervisor's thumbs on an answer, for the pilot's report.
RATINGS = ("up", "down")
# A sign-up waits for the owner's approval: the Google Health app is in Testing mode, so each
# person must also be added as a test user by hand before they can connect their data.
USER_STATUSES = ("pending", "approved", "rejected")
# A supervisor can create teams and read their weekly team reports (docs/teams.md); the owner
# grants the role. Everyone else is a member, who may join teams. HR is the contact for teams'
# check-in alerts (docs/escalation.md) and sees nothing else about them.
USER_ROLES = ("member", "supervisor", "hr")
TEAM_EVENTS = (
    "created",
    "code_rotated",
    "joined",
    "left",
    "levels_shared",
    "levels_unshared",
    "agreement_v2",  # existing member accepted daily and weekly aggregates
    "levels_viewed",  # the supervisor opened a report's named levels
    "removed",  # the supervisor or HR ended the membership of someone who left
)
# Who may end someone else's membership: the team's supervisor or its HR contact.
REMOVED_BY_ROLES = ("supervisor", "hr")
REMINDER_STATUSES = ("proposed", "active", "paused", "declined", "cancelled", "done")
REMINDER_SOURCES = ("person", "agent")
DELIVERY_CHANNELS = ("email", "in_app")
# skipped_late: the server was down at the time, and a reminder hours late helps nobody.
DELIVERY_STATUSES = (
    "sent",
    "failed",
    "skipped_quiet",
    "skipped_cap",
    "skipped_late",
    "skipped_off",
)
ALARM_STATUSES = ("pending", "sent", "suppressed", "expired")
TEAM_REPORT_STATUSES = ("ready", "withheld")  # withheld: fewer active members than the minimum
WEEKLY_RUN_STATUSES = ("running", "finished", "crashed")  # running and never finished: killed


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in USER_STATUSES)})", name="ck_users_status"
        ),
        CheckConstraint(
            f"role IN ({', '.join(repr(r) for r in USER_ROLES)})", name="ck_users_role"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    # scrypt hash; None for the local owner created by `python -m app.sync pull`.
    password_hash: Mapped[str | None] = mapped_column(String(256), default=None)
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    role: Mapped[str] = mapped_column(String(16), default="member", server_default="member")
    # The device's IANA time zone, sent by the app; reminders are due in it. None: FA_TIMEZONE.
    timezone: Mapped[str | None] = mapped_column(String(64), default=None)


class AuthSession(Base):
    """A signed-in device. Only the token's hash is stored: a database leak signs no one in."""

    __tablename__ = "auth_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class CalendarConnection(Base):
    """A user's Google Calendar sign-in, apart from Google Health's: Google's Health API refuses a
    token that also carries the calendar permission, so each has its own (app/sync/calendar.py).
    The token is stored encrypted, never in plain text."""

    __tablename__ = "calendar_connections"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    encrypted_token: Mapped[bytes] = mapped_column(LargeBinary)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(32), default="active")
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class GoogleConnection(Base):
    """A user's Google Health sign-in. The token is stored encrypted, never in plain text."""

    __tablename__ = "google_connections"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    encrypted_token: Mapped[bytes] = mapped_column(LargeBinary)
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    # "active", or "reconnect_needed" once Google rejects the refresh token (7 days in Testing).
    status: Mapped[str] = mapped_column(String(32), default="active")
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class DailyMetric(Base):
    """One metric on one local day, for one user and source (the columns in docs/metrics.md)."""

    __tablename__ = "daily_metrics"
    __table_args__ = (
        CheckConstraint(f"source IN {SOURCES}", name="ck_daily_metrics_source"),
        Index("ix_daily_metrics_user_metric_day", "user_id", "metric", "day"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    source: Mapped[str] = mapped_column(String(32), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    metric: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[float] = mapped_column(Float)


class SyncRun(Base):
    """One attempt to pull data, kept for the Data tab and for operational metrics."""

    __tablename__ = "sync_runs"
    __table_args__ = (
        CheckConstraint(f"source IN {SOURCES}", name="ck_sync_runs_source"),
        CheckConstraint(f"status IN {SYNC_STATUSES}", name="ck_sync_runs_status"),
        Index("ix_sync_runs_user_started", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="running")
    range_start: Mapped[date] = mapped_column(Date)
    range_end: Mapped[date] = mapped_column(Date)  # exclusive
    days_written: Mapped[int | None] = mapped_column(default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)  # safe to show the user
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Conversation(Base):
    """One of a person's chats. Long-term memory is the person's; its summary stays in the chat."""

    __tablename__ = "conversations"
    __table_args__ = (Index("ix_conversations_user_updated", "user_id", "updated_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(120), default="New chat")
    pinned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())  # first
    # This chat's short-term memory (`app.agent.summary`), and the last answer it reaches.
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    summary_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ChatMessage(Base):
    """One turn of a person's conversation with the agent (one thread per person).

    Assistant turns keep their verified claims, so older turns can be condensed to what was asked
    and what was verified, and the ids of the evidence they cite, so a follow-up can cite it too.
    """

    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint(f"role IN {CHAT_ROLES}", name="ck_chat_messages_role"),
        CheckConstraint(f"rating IS NULL OR rating IN {RATINGS}", name="ck_chat_messages_rating"),
        Index("ix_chat_messages_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))
    # Null only for messages from before conversations existed, until the migration files them.
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE", name="fk_chat_messages_conversation"),
        index=True,
        default=None,
    )
    action_ids: Mapped[list[str] | None] = mapped_column(JSON, default=None)
    # Reminders the agent prepared in this answer, each waiting for the person's tap on its card.
    reminder_ids: Mapped[list[str] | None] = mapped_column(JSON, default=None)
    # An unfinished clarification, usable only by the next reply within 24 hours.
    pending_log_expert: Mapped[str | None] = mapped_column(String(16), default=None)
    text: Mapped[str] = mapped_column(Text)
    # What a user turn asked about: {"kind": "finding", "id": ...} or {"kind": "metric", ...}.
    attachment: Mapped[dict | None] = mapped_column(JSON, default=None)
    # Assistant turns only.
    # Where the person can check it: {"title", "source", "url"}, set by code.
    sources: Mapped[list[dict] | None] = mapped_column(JSON, default=None)
    claims: Mapped[list[dict]] = mapped_column(JSON, default=list)  # verified claims
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    answered_by: Mapped[str | None] = mapped_column(String(32), default=None)  # expert, general
    routed: Mapped[bool | None] = mapped_column(Boolean, default=None)
    consulted: Mapped[list[str]] = mapped_column(JSON, default=list)
    refused: Mapped[bool] = mapped_column(Boolean, default=False)
    run_id: Mapped[str | None] = mapped_column(String(32), default=None)  # links to the trace
    # What the answer's model calls cost, in US dollars, for the daily spending caps.
    cost_usd: Mapped[float | None] = mapped_column(Float, default=None)
    rating: Mapped[str | None] = mapped_column(String(8), default=None)  # up or down, or none
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class EvidenceRecord(Base):
    """An `Evidence` a verified claim cited, kept so the app can show it and follow-ups cite it.

    Only cited evidence is kept: everything else a run computed can be recomputed from the data.
    """

    __tablename__ = "evidence"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    run_id: Mapped[str | None] = mapped_column(String(32), default=None)
    tool: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON)  # the whole Evidence, as JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# Fixed menus: the person chooses, nobody types, so nothing free-form enters memory from here.
CHECKIN_TAGS = ("hard_training", "alcohol", "late_meal", "stress", "travel", "feeling_sick")
CONTEXT_OPTIONS = (
    "travel",
    "work_or_exam_schedule",
    "more_training",
    "less_training",
    "illness",
    "new_device",
    "other",
    "rather_not_say",
)
QUESTION_STATUSES = ("asked", "answered", "dismissed")
FACT_STATUSES = ("candidate", "proposed", "approved", "declined")


class Finding(Base):
    """A verified change or association from an investigation run (episodic memory).

    A newer finding on the same metric supersedes the older one; findings are kept 90 days.
    """

    __tablename__ = "findings"
    __table_args__ = (Index("ix_findings_user_metric_created", "user_id", "metric", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    run_id: Mapped[str] = mapped_column(String(32))
    metric: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))  # change or association
    direction: Mapped[str | None] = mapped_column(String(8), default=None)
    text: Mapped[str] = mapped_column(Text)  # the verified claim, as shown
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    window_start: Mapped[date] = mapped_column(Date)  # the dates the evidence covers
    window_end: Mapped[date] = mapped_column(Date)
    effect: Mapped[float | None] = mapped_column(Float, default=None)  # |Cliff's delta| or |rho|
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class ContextQuestion(Base):
    """A question the agent asked about an unexplained change, and the person's answer.

    The prompt comes from a template and the options from a fixed menu; answers are kept 180 days.
    """

    __tablename__ = "context_questions"
    __table_args__ = (
        CheckConstraint(f"status IN {QUESTION_STATUSES}", name="ck_context_questions_status"),
        Index("ix_context_questions_user_asked", "user_id", "asked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    run_id: Mapped[str | None] = mapped_column(String(32), default=None)
    metric: Mapped[str] = mapped_column(String(64))
    prompt: Mapped[str] = mapped_column(Text)
    window_start: Mapped[date] = mapped_column(Date)
    window_end: Mapped[date] = mapped_column(Date)
    options: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="asked")
    answer: Mapped[str | None] = mapped_column(String(32), default=None)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CheckIn(Base):
    """The morning "how do you feel today?" rating (1 to 5) with fixed tags; kept 365 days."""

    __tablename__ = "checkins"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_checkins_rating"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    rating: Mapped[int]
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class Feedback(Base):
    """What a tester wrote to the team from the app: a report about one answer, or feedback on a
    whole chat. Kept with a copy of the answer it is about, so it still reads right if the chat is
    deleted; it goes when the person's account does."""

    __tablename__ = "feedback"
    __table_args__ = (CheckConstraint("kind IN ('report', 'feedback')", name="ck_feedback_kind"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("conversations.id", ondelete="SET NULL"), default=None
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="SET NULL"), default=None
    )
    quoted: Mapped[str | None] = mapped_column(Text, default=None)  # the answer, as it read
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Pulse(Base):
    """A team member's answer to the nightly question, "How demanding was your day?" (1 light to
    5 very heavy). One per person a day, whatever their teams; a supervisor only ever sees weekly
    team figures from at least five people (docs/teams.md)."""

    __tablename__ = "pulses"
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_pulses_rating"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    rating: Mapped[int]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class MemoryFact(Base):
    """Something the person said about themselves (semantic memory). The listener hears it as a
    candidate, it is proposed once said twice or asked for, and it is kept only once the person
    approves it. Not retrieved after 60 days unused."""

    __tablename__ = "memory_facts"
    __table_args__ = (
        CheckConstraint(f"kind IN {FACT_KINDS}", name="ck_memory_facts_kind"),
        CheckConstraint(f"status IN {FACT_STATUSES}", name="ck_memory_facts_status"),
        Index("ix_memory_facts_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(String(120))
    metrics: Mapped[list[str]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="proposed")
    source_run_id: Mapped[str | None] = mapped_column(String(32), default=None)  # provenance
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)  # who said it
    # What this says is no longer true: removed when the person keeps this one.
    replaces_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    # A card asking to forget the kept fact with this id: that fact is deleted with the card when
    # the person taps Forget, and stays when they keep it. Nothing else is kept on such a card.
    forgets_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    start_day: Mapped[date | None] = mapped_column(Date, default=None)  # an event's dates
    end_day: Mapped[date | None] = mapped_column(Date, default=None)
    seen: Mapped[int] = mapped_column(default=1, server_default="1")  # times heard
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    uses: Mapped[int] = mapped_column(default=0)


class OutsideLookup(Base):
    """A food or web lookup: the cache, and what counts against the person's daily searches. The
    query is general by rule (`app.outside`), so results are shared; the person is kept for the cap.
    """

    __tablename__ = "outside_lookups"
    __table_args__ = (
        CheckConstraint("kind IN ('food', 'web')", name="ck_outside_lookups_kind"),
        Index("ix_outside_lookups_query", "kind", "query", "created_at"),
        Index("ix_outside_lookups_user", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(8))
    query: Mapped[str] = mapped_column(String(200))
    answer: Mapped[dict] = mapped_column(JSON)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MemoryInterest(Base):
    """What a person keeps coming back to, learned from what they do, not from what they say.

    `score` is as of `updated_at` and halves every 30 days. Muted topics are the person's call.
    """

    __tablename__ = "memory_interests"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    topic: Mapped[str] = mapped_column(String(64), primary_key=True)  # a metric
    score: Mapped[float] = mapped_column(Float, default=0.0)
    muted: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class MemoryEpisode(Base):
    """What a chat found, as one dated line for the person's other chats. Written by code from the
    chat's verified claims once it goes idle, so it needs no approval; it goes with the chat."""

    __tablename__ = "memory_episodes"
    __table_args__ = (
        UniqueConstraint("conversation_id", name="uq_memory_episodes_conversation"),
        Index("ix_memory_episodes_user_day", "user_id", "day"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    day: Mapped[date] = mapped_column(Date)
    text: Mapped[str] = mapped_column(String(300))
    metrics: Mapped[list[str]] = mapped_column(JSON, default=list)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    through: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # the chat's use it covers
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


ACTION_STATUSES = (
    "draft",
    "executing",
    "succeeded",
    "failed",
    "unknown",
    "cancelled",
    "undoing",
    "undone",
)


class HealthAction(Base):
    """The exact reviewed payload and durable execution claim for a health-record write."""

    __tablename__ = "health_actions"
    __table_args__ = (
        UniqueConstraint("user_id", "request_key", name="uq_health_actions_request"),
        Index(
            "uq_health_actions_active_payload",
            "user_id",
            "fingerprint",
            unique=True,
            sqlite_where=text("status NOT IN ('cancelled', 'undone')"),
            postgresql_where=text("status NOT IN ('cancelled', 'undone')"),
        ),
        CheckConstraint("kind IN ('food', 'workout')", name="ck_health_actions_kind"),
        CheckConstraint("version > 0", name="ck_health_actions_version"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ACTION_STATUSES)})",
            name="ck_health_actions_status",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    request_key: Mapped[str] = mapped_column(String(64))
    fingerprint: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    provider_name: Mapped[str | None] = mapped_column(String(512), default=None)
    operation_name: Mapped[str | None] = mapped_column(String(512), default=None)
    pending_operation: Mapped[str | None] = mapped_column(String(16), default=None)
    error: Mapped[str | None] = mapped_column(String(160), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class HealthActionEvent(Base):
    """Append-only snapshots: revision, confirmation and outcome, never model authorization."""

    __tablename__ = "health_action_events"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    action_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("health_actions.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column()
    event: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Team(Base):
    """A supervisor's group of people. The supervisor sees aggregates, never a member's data."""

    __tablename__ = "teams"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    supervisor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(80))
    invite_code: Mapped[str] = mapped_column(String(16), unique=True)
    report_email: Mapped[str | None] = mapped_column(String(320), default=None)
    # Which of the team's emails go out; off stops only the email (docs/teams.md).
    email_report: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    email_alerts: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    email_disconnects: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    # Who receives the team's check-in alerts (HR only) (docs/escalation.md).
    hr_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )


class TeamMembership(Base):
    """One person in one team, kept after they leave as a record of what they agreed to.

    Joining shares only team aggregates. Showing one's own named weekly levels is a second,
    separate consent, off until the person turns it on.
    """

    __tablename__ = "team_memberships"
    __table_args__ = (
        Index(
            "uq_team_memberships_active",
            "team_id",
            "user_id",
            unique=True,
            sqlite_where=text("left_at IS NULL"),
            postgresql_where=text("left_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    consent_version: Mapped[str] = mapped_column(String(32))
    share_levels: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    levels_consent_version: Mapped[str | None] = mapped_column(String(32), default=None)
    # When this member was last counted in a supervisor's "not syncing" message
    # (app/teams/disconnects.py); a later successful sync starts a new stretch. Never shown.
    disconnect_reported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    levels_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    # The third consent: check-in alerts to HR only (docs/escalation.md).
    checkin_alerts: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    checkin_consent_version: Mapped[str | None] = mapped_column(String(32), default=None)
    checkin_changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    # Set when the supervisor or HR ended this membership for someone who left (left_at is then
    # the same moment); unset when the person left themselves. Never shown to the supervisor.
    removed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    removed_by_role: Mapped[str | None] = mapped_column(String(16), default=None)


class DemoTeam(Base):
    """A team made by `python -m app.teams demo-team`, recorded when it was made, so its removal
    deletes exactly what the command created and nothing that only looks like it."""

    __tablename__ = "demo_teams"

    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class DemoAccount(Base):
    """A made-up account the demo-team command created, and the demo team it was made for."""

    __tablename__ = "demo_accounts"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("demo_teams.team_id", ondelete="CASCADE"), index=True
    )


class TeamEvent(Base):
    """Append-only record of who joined, left, shared or changed a team's code, and when."""

    __tablename__ = "team_events"
    __table_args__ = (
        CheckConstraint(
            f"event IN ({', '.join(repr(e) for e in TEAM_EVENTS)})", name="ck_team_events_event"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    event: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


TEAM_ACTION_KINDS = ("challenge", "message")
TEAM_ACTION_STATUSES = ("proposed", "approved", "declined")
# A team event's type (docs/change-memory.md), from a fixed menu; "other" for a team event that
# fits none. Unset only on notes written before types were required. Everything said about an
# event outside the supervisor's own screen is written from its type and dates
# (app/teams/event_schema.py).
EVENT_CATEGORIES = (
    "deadline",
    "launch",
    "travel",
    "holiday",
    "reorganisation",
    "onboarding",
    "offsite",
    "workshop",
    "other",
)
# What the supervisor reported about a confirmed change; unset means unknown.
IMPLEMENTATIONS = ("tried", "not_tried")
# How a change's outcome is compared: the 28 days before it (every change made in the app so far,
# measured once it ends), or only observed over the days chosen when it was recorded.
COMPARISONS = ("before_the_change", "observation_only")


class TeamNote(Base):
    """A dated team event the supervisor recorded: a deadline, a launch, an offsite. It explains
    timing. Its type and dates are what every reader gets; the memo is the supervisor's own,
    shown only on their screen and read by nothing else (#246)."""

    __tablename__ = "team_notes"
    __table_args__ = (
        CheckConstraint(
            f"category IS NULL OR category IN ({', '.join(repr(c) for c in EVENT_CATEGORIES)})",
            name="ck_team_notes_category",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    memo: Mapped[str | None] = mapped_column(String(300), default=None)
    starts_on: Mapped[date | None] = mapped_column(Date, default=None)
    ends_on: Mapped[date | None] = mapped_column(Date, default=None)
    category: Mapped[str | None] = mapped_column(String(16), default=None)
    # Written before 2026-12-04 as free text: its words were moved to the memo, unread since.
    legacy: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # The supervisor's message it was made from, if any: deleting the note forgets that too.
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    lifecycle: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    revisions: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class TeamAction(Base):
    """A change for the whole team: proposed (by the old team agent, or recorded by an assistant
    from the supervisor's agreement in a chat), or started by the supervisor; nothing reaches the
    members until it is approved in the app. Approval, what the supervisor reported about trying
    it, and any outcome are separate facts (docs/change-memory.md)."""

    __tablename__ = "team_actions"
    __table_args__ = (
        UniqueConstraint("team_id", "request_id", name="uq_team_actions_request"),
        CheckConstraint(
            "implementation IS NULL OR implementation IN "
            f"({', '.join(repr(i) for i in IMPLEMENTATIONS)})",
            name="ck_team_actions_implementation",
        ),
        CheckConstraint(
            f"comparison IS NULL OR comparison IN ({', '.join(repr(c) for c in COMPARISONS)})",
            name="ck_team_actions_comparison",
        ),
        CheckConstraint(
            f"kind IN ({', '.join(repr(k) for k in TEAM_ACTION_KINDS)})",
            name="ck_team_actions_kind",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in TEAM_ACTION_STATUSES)})",
            name="ck_team_actions_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(400))
    metric: Mapped[str | None] = mapped_column(String(32), default=None)
    starts_on: Mapped[date | None] = mapped_column(Date, default=None)
    ends_on: Mapped[date | None] = mapped_column(Date, default=None)
    status: Mapped[str] = mapped_column(String(16), default="proposed")
    # Who planned it: the agent (waits for approval) or the supervisor (approved as made).
    source: Mapped[str] = mapped_column(String(16), default="agent", server_default="agent")
    # Which change from the playbook (`app.teams.playbook`), "custom", or None from the old chat.
    play: Mapped[str | None] = mapped_column(String(32), default=None)
    proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Recorded by an assistant: the caller's own id for the request, so a retry returns the same
    # record, and the connection it came through (kept if the token is later revoked).
    request_id: Mapped[str | None] = mapped_column(String(64), default=None)
    token_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    # Explicit links, given by the supervisor: the event it is for, the finding that prompted it.
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("team_notes.id", ondelete="SET NULL"), default=None
    )
    finding_report_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, default=None)
    finding_evidence_id: Mapped[str | None] = mapped_column(String(32), default=None)
    # Tracking, chosen when recorded and before any outcome exists: `metric` above, the days
    # observed and how they are compared. Unset metric: not tracked, never measured.
    observe_starts_on: Mapped[date | None] = mapped_column(Date, default=None)
    observe_ends_on: Mapped[date | None] = mapped_column(Date, default=None)
    comparison: Mapped[str | None] = mapped_column(
        String(24), default="before_the_change", server_default="before_the_change"
    )
    # What the supervisor reports now, once it started; unset is unknown, never inferred. Each
    # answer is also kept in `team_action_marks`, so a later correction or undo does not rewrite
    # what was on record on an earlier day.
    implementation: Mapped[str | None] = mapped_column(String(12), default=None)
    implementation_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )


class TeamActionMark(Base):
    """One answer to "Did the team try it?", kept as given: tried, not tried, or taken back (an
    unset `implementation`). Never edited or deleted, so a question about a past day reads the
    answer on record that day."""

    __tablename__ = "team_action_marks"
    __table_args__ = (
        CheckConstraint(
            "implementation IS NULL OR implementation IN "
            f"({', '.join(repr(i) for i in IMPLEMENTATIONS)})",
            name="ck_team_action_marks_implementation",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    action_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_actions.id", ondelete="CASCADE"), index=True
    )
    implementation: Mapped[str | None] = mapped_column(String(12), default=None)
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class TeamChatMessage(Base):
    """The supervisor's conversation with the team agent: team figures only."""

    __tablename__ = "team_chat_messages"
    __table_args__ = (
        Index("ix_team_chat_team_created", "team_id", "created_at"),
        CheckConstraint(
            f"rating IS NULL OR rating IN {RATINGS}", name="ck_team_chat_messages_rating"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("teams.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))  # supervisor or agent
    text: Mapped[str] = mapped_column(String(2000))
    evidence: Mapped[list | None] = mapped_column(JSON, default=None)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    rating: Mapped[str | None] = mapped_column(String(8), default=None)  # up or down, or none
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Spend(Base):
    """What answering cost, kept apart from the chats: deleting a chat must not hand back its
    share of the day's spending cap. One row per charge; deleted only with the person."""

    __tablename__ = "spend"
    __table_args__ = (Index("ix_spend_user_at", "user_id", "at"), Index("ix_spend_at", "at"))

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))  # answer, or background (listener, summary)
    cost_usd: Mapped[float] = mapped_column(Float)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


TRACE_OUTCOMES = ("answered", "answered_in_part", "budget", "failed_checks", "refused", "failed")


class AnswerTrace(Base):
    """How one answer was reached, kept after a restart: the AgentOps record of each answer.

    One row per assistant answer in either chat, deleted with it. `steps` is the agent's full
    trace (tool calls, checks, model calls), held in the database only; reports read the counts.
    """

    __tablename__ = "answer_traces"
    __table_args__ = (
        CheckConstraint(f"outcome IN {TRACE_OUTCOMES}", name="ck_answer_traces_outcome"),
        CheckConstraint(
            "(message_id IS NULL) != (team_message_id IS NULL)", name="ck_answer_traces_one_chat"
        ),
        Index("ix_answer_traces_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("chat_messages.id", ondelete="CASCADE"), unique=True, default=None
    )
    team_message_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("team_chat_messages.id", ondelete="CASCADE"), unique=True, default=None
    )
    run_id: Mapped[str | None] = mapped_column(String(32), default=None)
    outcome: Mapped[str] = mapped_column(String(24))
    stop_reason: Mapped[str] = mapped_column(String(32))
    question_type: Mapped[str | None] = mapped_column(String(32), default=None)  # the router's
    latency_ms: Mapped[int] = mapped_column()
    stages_ms: Mapped[dict] = mapped_column(JSON, default=dict)  # model, router, guard, other
    model_calls: Mapped[int] = mapped_column(default=0)
    tool_calls: Mapped[int] = mapped_column(default=0)
    tool_errors: Mapped[int] = mapped_column(default=0)
    repair_rounds: Mapped[int] = mapped_column(default=0)
    rejected_claims: Mapped[int] = mapped_column(default=0)
    summary_fell_back: Mapped[bool] = mapped_column(Boolean, default=False)
    guard_down: Mapped[bool] = mapped_column(Boolean, default=False)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class TeamAlert(Base):
    """A change in a team's aggregate, raised once. Holds team figures only, never a member."""

    __tablename__ = "team_alerts"
    __table_args__ = (Index("ix_team_alerts_team_metric", "team_id", "metric"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    metric: Mapped[str] = mapped_column(String(32))
    direction: Mapped[str] = mapped_column(String(8))
    # concern, improvement, or change (load and bedtime): good news waits for the weekly report.
    kind: Mapped[str] = mapped_column(String(16), default="change", server_default="change")
    text: Mapped[str] = mapped_column(String(400))
    evidence: Mapped[dict] = mapped_column(JSON)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class TeamReport(Base):
    """One team's week: aggregates and text only. Named levels are read fresh when the report is
    opened, never stored, so a member who stops sharing disappears from past weeks too."""

    __tablename__ = "team_reports"
    __table_args__ = (
        UniqueConstraint("team_id", "week_start", name="uq_team_reports_week"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in TEAM_REPORT_STATUSES)})",
            name="ck_team_reports_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    week_start: Mapped[date] = mapped_column(Date)  # a Monday
    status: Mapped[str] = mapped_column(String(16))
    members_total: Mapped[int] = mapped_column()  # active members when it was made
    members_included: Mapped[int] = mapped_column()  # those with data that week
    headline: Mapped[str] = mapped_column(Text)
    body: Mapped[dict] = mapped_column(JSON)  # sections, each citing an evidence id
    evidence: Mapped[dict] = mapped_column(JSON)  # id -> the aggregate evidence it cites
    generated_by: Mapped[str] = mapped_column(String(16), default="template")
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class WeeklyRun(Base):
    """One run of the Monday job (`python -m app.teams weekly`), written apart from its reports,
    so a crash that rolls them back still leaves a record. Monitoring reads whether the scheduled
    run for a week finished, and which teams it paused, from here (docs/monitoring.md)."""

    __tablename__ = "weekly_runs"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in WEEKLY_RUN_STATUSES)})",
            name="ck_weekly_runs_status",
        ),
        Index("ix_weekly_runs_week", "week_start", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    week_start: Mapped[date] = mapped_column(Date)  # the Monday of the week it reported on
    scheduled: Mapped[bool] = mapped_column(Boolean)  # started by the cron (`--scheduled`)
    every_team: Mapped[bool] = mapped_column(Boolean)  # not limited by `--team`
    status: Mapped[str] = mapped_column(String(16), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    ready: Mapped[int] = mapped_column(default=0)
    withheld: Mapped[int] = mapped_column(default=0)
    paused: Mapped[list] = mapped_column(JSON, default=list)  # team ids, never names
    emailed: Mapped[int] = mapped_column(default=0)
    email_failures: Mapped[int] = mapped_column(default=0)
    briefed: Mapped[int] = mapped_column(default=0)
    error_type: Mapped[str | None] = mapped_column(String(80), default=None)  # never the message


class TeamMetricWeek(Base):
    """Every explorer metric's figure for one team's week (app.teams.explorer), computed once and
    kept: made with the week's report, or on the first request for a finished week. A daily value
    carries no time it was synced, so a week is never recomputed: a later sync cannot change a
    figure already shown, and `made_at` says from when it was known. Aggregates only."""

    __tablename__ = "team_metric_weeks"
    __table_args__ = (UniqueConstraint("team_id", "week_start", name="uq_team_metric_weeks_week"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    week_start: Mapped[date] = mapped_column(Date)  # a Monday
    members_total: Mapped[int] = mapped_column()  # active members when it was made
    members_with_data: Mapped[int] = mapped_column()  # those with any live data then
    results: Mapped[dict] = mapped_column(JSON)  # metric -> its evidence record
    made_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Reminder(Base):
    """A time-based reminder the person set, or one the agent proposed for them to approve.

    `schedule` is a validated `app.reminders.schedule` value; `next_due_at` is when it is next sent
    (UTC), kept so delivery reads due rows without recomputing every schedule.
    """

    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in REMINDER_STATUSES)})",
            name="ck_reminders_status",
        ),
        CheckConstraint(
            f"source IN ({', '.join(repr(s) for s in REMINDER_SOURCES)})",
            name="ck_reminders_source",
        ),
        CheckConstraint("version > 0", name="ck_reminders_version"),
        Index("ix_reminders_due", "status", "next_due_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(String(280))
    schedule: Mapped[dict] = mapped_column(JSON)
    timezone: Mapped[str] = mapped_column(String(64))
    channels: Mapped[list] = mapped_column(JSON)  # "email", "in_app"
    status: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str | None] = mapped_column(String(280), default=None)  # why the agent asked
    evidence_id: Mapped[str | None] = mapped_column(String(32), default=None)
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class NotificationSetting(Base):
    """How much the person wants to hear from Patterns; the defaults apply until they change it."""

    __tablename__ = "notification_settings"
    __table_args__ = (
        CheckConstraint("max_per_day BETWEEN 1 AND 10", name="ck_notification_settings_cap"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # Local "HH:MM"; both None when quiet hours are off. The defaults live in the store.
    quiet_start: Mapped[str | None] = mapped_column(String(5))
    quiet_end: Mapped[str | None] = mapped_column(String(5))
    max_per_day: Mapped[int] = mapped_column(default=3)  # applies to suggestions, not your own
    email: Mapped[bool] = mapped_column(default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class UnusualNightSetting(Base):
    """The one-night message (app/teams/unusual_night.py): off until the person turns it on, and
    when it last went out, so it goes at most once per GAP even when two syncs overlap."""

    __tablename__ = "unusual_night_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(default=False)
    last_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ReminderDelivery(Base):
    """One send of a reminder on one channel. Unique per due time, so it happens once even when
    two copies of the API overlap during a deploy."""

    __tablename__ = "reminder_deliveries"
    __table_args__ = (
        UniqueConstraint("reminder_id", "due_at", "channel", name="uq_reminder_deliveries_once"),
        CheckConstraint(
            f"channel IN ({', '.join(repr(c) for c in DELIVERY_CHANNELS)})",
            name="ck_reminder_deliveries_channel",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in DELIVERY_STATUSES)})",
            name="ck_reminder_deliveries_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reminder_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reminders.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    channel: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16))
    error: Mapped[str | None] = mapped_column(String(200), default=None)  # safe to show
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Notification(Base):
    """What the app's inbox shows: a reminder that came due, later the smart alarms."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(16))  # reminder
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(400))
    link: Mapped[str | None] = mapped_column(String(200), default=None)  # an app path
    reminder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reminders.id", ondelete="SET NULL"), default=None
    )
    # The smart alarm it carries, so the inbox can ask whether it was useful.
    alarm_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("alarms.id", ondelete="SET NULL"), default=None
    )
    # The memory it asks about, so the inbox can offer to keep it.
    fact_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("memory_facts.id", ondelete="SET NULL"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Alarm(Base):
    """A smart alarm: something in the person's data worth knowing, found by a detector.

    `pending` until it can be sent (outside quiet hours, under the daily cap); `suppressed` with a
    reason when it is not sent at all, kept for the evaluation; `expired` when it waited too long.
    """

    __tablename__ = "alarms"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in ALARM_STATUSES)})", name="ck_alarms_status"
        ),
        CheckConstraint(
            "feedback IS NULL OR feedback IN ('useful', 'not_useful')", name="ck_alarms_feedback"
        ),
        Index("ix_alarms_user_key", "user_id", "key", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(16))  # day, streak, finding, data
    metric: Mapped[str | None] = mapped_column(String(64), default=None)
    key: Mapped[str] = mapped_column(String(96))  # what the cooldown is kept by
    day: Mapped[date] = mapped_column(Date)
    severity: Mapped[float] = mapped_column(Float)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(String(600))
    written_by: Mapped[str] = mapped_column(String(16), default="template")  # or an expert
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)  # the explanation's model cost
    status: Mapped[str] = mapped_column(String(16), default="pending")
    reason: Mapped[str | None] = mapped_column(String(32), default=None)  # why not sent
    feedback: Mapped[str | None] = mapped_column(String(16), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class AlarmSetting(Base):
    """Which smart alarms the person wants; the defaults apply until they change something."""

    __tablename__ = "alarm_settings"
    __table_args__ = (
        CheckConstraint(
            "sensitivity IN ('fewer', 'normal', 'more')", name="ck_alarm_settings_sensitivity"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(default=True)
    muted_kinds: Mapped[list[str]] = mapped_column(JSON, default=list)
    sensitivity: Mapped[str] = mapped_column(String(8), default="normal")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


# A check-in alert waits while the person can still turn it off, then goes to HR only.
CHECKIN_STATUSES = ("waiting", "withdrawn", "sent")
CHECKIN_OUTCOMES = ("checked_in", "not_needed")
CHECKIN_EVENTS = ("raised", "withdrawn", "sent", "opened", "marked", "reminded")


class CheckinAlert(Base):
    """One person's sustained, extreme change, raised by code for the people responsible.

    The evidence is shown to the person only; HR sees that an alert exists, for
    whom and when, never a metric or value (docs/escalation.md). No model reads this table.
    """

    __tablename__ = "checkin_alerts"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in CHECKIN_STATUSES)})",
            name="ck_checkin_alerts_status",
        ),
        # At most one waiting alert per person and team, whatever runs at the same time.
        Index(
            "uq_checkin_alerts_waiting",
            "team_id",
            "user_id",
            unique=True,
            sqlite_where=text("status = 'waiting'"),
            postgresql_where=text("status = 'waiting'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    rule: Mapped[str] = mapped_column(String(32))  # the rule's version, e.g. checkin-v1
    last_day: Mapped[date] = mapped_column(Date)  # the window's last day
    evidence: Mapped[list[dict]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="waiting")
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    send_after: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CheckinMark(Base):
    """What one recipient did with an alert (HR now; supervisor records are historical).

    Notes never reach a model.
    """

    __tablename__ = "checkin_marks"
    __table_args__ = (
        UniqueConstraint("alert_id", "user_id", name="uq_checkin_marks_recipient"),
        CheckConstraint(
            f"outcome IS NULL OR outcome IN ({', '.join(repr(o) for o in CHECKIN_OUTCOMES)})",
            name="ck_checkin_marks_outcome",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    alert_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("checkin_alerts.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(16))  # hr; supervisor is historical
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    outcome: Mapped[str | None] = mapped_column(String(16), default=None)
    note: Mapped[str | None] = mapped_column(String(500), default=None)
    marked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class CheckinEvent(Base):
    """Append-only log of every step of a check-in alert, with who and when; no health data."""

    __tablename__ = "checkin_events"
    __table_args__ = (
        CheckConstraint(
            f"event IN ({', '.join(repr(e) for e in CHECKIN_EVENTS)})",
            name="ck_checkin_events_event",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    alert_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("checkin_alerts.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    event: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class HrInvite(Base):
    """A supervisor's invitation for someone to become their team's HR contact.

    Only a hash of the token is stored; the token itself is in the link emailed to `email`, so
    signing up with it shows the person received that email (docs/escalation.md).
    """

    __tablename__ = "hr_invites"
    __table_args__ = (
        # One open invitation per team: two that overlap cannot both stay valid.
        Index(
            "uq_hr_invites_open_team",
            "team_id",
            unique=True,
            sqlite_where=text("accepted_at IS NULL"),
            postgresql_where=text("accepted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), index=True
    )
    email: Mapped[str] = mapped_column(String(320))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class OAuthClient(Base):
    """An assistant that registered itself for OAuth sign-in (RFC 7591), such as claude.ai or
    Codex. Anyone may register; registering grants nothing until a person presses Allow."""

    __tablename__ = "oauth_clients"

    client_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    info: Mapped[dict] = mapped_column(JSON)  # the registered metadata, as the SDK models it
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class OAuthRequest(Base):
    """One OAuth sign-in in progress: what the assistant asked for, then, once the person allows
    it in the app, a one-time code (only its hash) that the assistant trades for tokens."""

    __tablename__ = "oauth_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[str] = mapped_column(
        ForeignKey("oauth_clients.client_id", ondelete="CASCADE"), index=True
    )
    params: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), default=None
    )
    code_hash: Mapped[str | None] = mapped_column(String(64), unique=True, default=None)
    code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class AccessToken(Base):
    """A personal access token for the MCP server (docs/mcp.md). Only a hash is stored; the
    token is shown once when made. Revoking it, or deleting the account, stops it at once."""

    __tablename__ = "access_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Set when the assistant signed in through OAuth instead of a pasted token (docs/mcp.md): the
    # access token then expires and is renewed with the refresh token, both rotated each time.
    client_id: Mapped[str | None] = mapped_column(
        ForeignKey("oauth_clients.client_id", ondelete="CASCADE"), default=None, index=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    refresh_hash: Mapped[str | None] = mapped_column(String(64), unique=True, default=None)
    refresh_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )


HARNESS_KINDS = ("calendar_days", "team_event")
HARNESS_STATUSES = ("pending", "approved", "declined")


class HarnessSubmission(Base):
    """What a harness sent through MCP: untrusted, checked against a schema, and held until the
    person (or, for a team event, the supervisor) approves it in the app (docs/mcp.md)."""

    __tablename__ = "harness_submissions"
    __table_args__ = (
        CheckConstraint(
            f"kind IN ({', '.join(repr(k) for k in HARNESS_KINDS)})",
            name="ck_harness_submissions_kind",
        ),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in HARNESS_STATUSES)})",
            name="ck_harness_submissions_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), default=None
    )
    token_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("access_tokens.id", ondelete="SET NULL"), default=None
    )
    kind: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class WellbeingResponse(Base):
    """A voluntary WHO-5 response for one membership and weekly collection round."""

    __tablename__ = "wellbeing_responses"
    __table_args__ = (CheckConstraint("score >= 0 AND score <= 100", name="ck_wellbeing_score"),)

    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_memberships.id", ondelete="CASCADE"), primary_key=True
    )
    round_start: Mapped[date] = mapped_column(Date, primary_key=True)
    completed_on: Mapped[date] = mapped_column(Date)
    answers: Mapped[list] = mapped_column(JSON)
    score: Mapped[int] = mapped_column()
    consent_version: Mapped[str] = mapped_column(String(32))


class HarnessCall(Base):
    """One MCP tool call, for the person's own activity view and operations: which tool, whether
    it worked, when. Never its inputs or results (docs/mcp.md)."""

    __tablename__ = "harness_calls"
    __table_args__ = (Index("ix_harness_calls_token_at", "token_id", "at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("access_tokens.id", ondelete="CASCADE"), default=None
    )
    tool: Mapped[str] = mapped_column(String(40))
    ok: Mapped[bool] = mapped_column(Boolean)
    # Refused on purpose (no access, a screened note, bad input), not failed. Null on calls
    # recorded before 2026-11-29, when the two were not told apart.
    refused: Mapped[bool | None] = mapped_column(Boolean, default=None)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ActionObservation(Base):
    """Dates fixed before observing an action, and its one ready notification claim."""

    __tablename__ = "action_observations"
    action_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_actions.id", ondelete="CASCADE"), primary_key=True
    )
    start: Mapped[date] = mapped_column(Date)
    end: Mapped[date] = mapped_column(Date)
    baseline_start: Mapped[date] = mapped_column(Date)
    baseline_end: Mapped[date] = mapped_column(Date)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class ActionFeedback(Base):
    """Optional helpfulness, separate from measured changes and WHO-5."""

    __tablename__ = "action_feedback"
    __table_args__ = (
        CheckConstraint(
            "rating IS NULL OR (rating >= 0 AND rating <= 5)", name="ck_action_feedback_rating"
        ),
    )
    action_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_actions.id", ondelete="CASCADE"), primary_key=True
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_memberships.id", ondelete="CASCADE"), primary_key=True
    )
    rating: Mapped[int | None] = mapped_column(default=None)
    consent_version: Mapped[str] = mapped_column(String(32))


class SupervisorAlertSharing(Base):
    """Separate, optional permission for a supervisor's assistant to read sent alerts."""

    __tablename__ = "supervisor_alert_sharing"
    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_memberships.id", ondelete="CASCADE"), primary_key=True
    )
    consent_version: Mapped[str] = mapped_column(String(32))

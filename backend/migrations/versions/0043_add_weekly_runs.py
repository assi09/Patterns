"""Record each run of the Monday job: its week, whether it was the scheduled run, when it started
and finished, its counts and the teams it paused, apart from the reports it made

Revision ID: 0043
Revises: 0042
Create Date: 2026-11-29 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0043"
down_revision: str | Sequence[str] | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "weekly_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("scheduled", sa.Boolean(), nullable=False),
        sa.Column("every_team", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ready", sa.Integer(), nullable=False),
        sa.Column("withheld", sa.Integer(), nullable=False),
        sa.Column("paused", sa.JSON(), nullable=False),
        sa.Column("emailed", sa.Integer(), nullable=False),
        sa.Column("email_failures", sa.Integer(), nullable=False),
        sa.Column("briefed", sa.Integer(), nullable=False),
        sa.Column("error_type", sa.String(length=80), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'finished', 'crashed')", name="ck_weekly_runs_status"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_weekly_runs_week", "weekly_runs", ["week_start", "started_at"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_weekly_runs_week", table_name="weekly_runs")
    op.drop_table("weekly_runs")

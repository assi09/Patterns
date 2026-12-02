"""Fixed action observation dates and voluntary helpfulness.

Revision ID: 0048
Revises: 0047
"""

import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "action_observations",
        sa.Column("action_id", sa.Uuid(), nullable=False),
        sa.Column("start", sa.Date(), nullable=False),
        sa.Column("end", sa.Date(), nullable=False),
        sa.Column("baseline_start", sa.Date(), nullable=False),
        sa.Column("baseline_end", sa.Date(), nullable=False),
        sa.Column("notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["action_id"], ["team_actions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("action_id"),
    )
    op.create_table(
        "action_feedback",
        sa.Column("action_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("consent_version", sa.String(32), nullable=False),
        sa.CheckConstraint(
            "rating IS NULL OR (rating >= 0 AND rating <= 5)", name="ck_action_feedback_rating"
        ),
        sa.ForeignKeyConstraint(["action_id"], ["team_actions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["membership_id"], ["team_memberships.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("action_id", "membership_id"),
    )


def downgrade() -> None:
    op.drop_table("action_feedback")
    op.drop_table("action_observations")

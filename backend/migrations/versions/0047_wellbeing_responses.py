"""Add voluntary weekly WHO-5 responses.

Revision ID: 0047
Revises: 0046
"""

import sqlalchemy as sa
from alembic import op

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wellbeing_responses",
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("round_start", sa.Date(), nullable=False),
        sa.Column("completed_on", sa.Date(), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("consent_version", sa.String(32), nullable=False),
        sa.CheckConstraint("score >= 0 AND score <= 100", name="ck_wellbeing_score"),
        sa.ForeignKeyConstraint(["membership_id"], ["team_memberships.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("membership_id", "round_start"),
    )


def downgrade() -> None:
    op.drop_table("wellbeing_responses")

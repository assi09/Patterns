"""Optional assistant check-in sharing and event revision history.

Revision ID: 0049
Revises: 0048
"""

import sqlalchemy as sa
from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "supervisor_alert_sharing",
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("consent_version", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["membership_id"], ["team_memberships.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("membership_id"),
    )
    op.add_column(
        "team_notes", sa.Column("lifecycle", sa.String(16), server_default="active", nullable=False)
    )
    op.add_column(
        "team_notes", sa.Column("revisions", sa.JSON(), server_default="[]", nullable=False)
    )


def downgrade() -> None:
    op.drop_column("team_notes", "revisions")
    op.drop_column("team_notes", "lifecycle")
    op.drop_table("supervisor_alert_sharing")

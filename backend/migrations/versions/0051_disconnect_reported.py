"""Remember when a member was counted in a supervisor's "not syncing" message.

app/teams/disconnects.py counts each member once per stretch without data, and never names them.

Revision ID: 0051
Revises: 0050
"""

import sqlalchemy as sa
from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "team_memberships",
        sa.Column("disconnect_reported_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("team_memberships", "disconnect_reported_at")

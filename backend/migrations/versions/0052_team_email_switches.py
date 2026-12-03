"""Let a supervisor choose, team by team, which of its emails go out.

The Monday report, the daily team-change alerts and the "members not syncing" count each have a
switch, on by default as they were before (docs/teams.md).

Revision ID: 0052
Revises: 0051
"""

import sqlalchemy as sa
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

COLUMNS = ("email_report", "email_alerts", "email_disconnects")


def upgrade() -> None:
    for name in COLUMNS:
        op.add_column(
            "teams", sa.Column(name, sa.Boolean(), server_default=sa.true(), nullable=False)
        )


def downgrade() -> None:
    for name in reversed(COLUMNS):
        op.drop_column("teams", name)

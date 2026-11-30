"""Tell a refused MCP call from one that failed, so monitoring can count blocked actions

Revision ID: 0044
Revises: 0043
Create Date: 2026-11-29 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0044"
down_revision: str | Sequence[str] | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema. Calls recorded before this stay unknown (null): a failure then was not
    told apart from a refusal."""
    op.add_column("harness_calls", sa.Column("refused", sa.Boolean(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("harness_calls", "refused")

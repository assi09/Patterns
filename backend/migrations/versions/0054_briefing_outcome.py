"""Record the Monday briefing's code-only kind as answered, not failed.

From 2026-12-01 the briefing's five fixed sections (`stop_reason` `fixed_metrics`) were missing
from the team agent's outcome map, so each was stored as a failed answer, and the monitoring of
answers counted every Monday's briefings as failures (docs/monitoring.md). Data only.

Revision ID: 0054
Revises: 0053
"""

from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE answer_traces SET outcome = 'answered' "
        "WHERE stop_reason = 'fixed_metrics' AND outcome = 'failed'"
    )


def downgrade() -> None:
    # The stored outcome was a mistake; going back does not bring it back.
    pass

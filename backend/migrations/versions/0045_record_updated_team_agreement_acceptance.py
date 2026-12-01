"""Record updated team agreement acceptance

Revision ID: 0045
Revises: 0044
Create Date: 2026-11-30 22:19:25.339281

"""

import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

PREVIOUS = (
    "'created', 'code_rotated', 'joined', 'left', 'levels_shared', "
    "'levels_unshared', 'levels_viewed'"
)


def _events(allowed: str) -> None:
    with op.batch_alter_table("team_events") as batch:
        batch.drop_constraint("ck_team_events_event", type_="check")
        batch.create_check_constraint("ck_team_events_event", f"event IN ({allowed})")


def upgrade() -> None:
    _events(PREVIOUS + ", 'agreement_v2'")


def downgrade() -> None:
    # An existing acceptance must survive a deployment rollback.
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM team_events WHERE event = 'agreement_v2'")
    ):
        raise RuntimeError(
            "Restore a backup to downgrade a database with recorded team agreements."
        )
    _events(PREVIOUS)

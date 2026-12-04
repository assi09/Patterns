"""Let a team's supervisor or HR contact end the membership of someone who left.

The membership records who ended it and in which role; the team's event log gets a `removed`
event (docs/teams.md, "Someone who left").

Revision ID: 0053
Revises: 0052
"""

import sqlalchemy as sa
from alembic import op

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

PREVIOUS = (
    "'created', 'code_rotated', 'joined', 'left', 'levels_shared', "
    "'levels_unshared', 'levels_viewed', 'agreement_v2'"
)


def _events(allowed: str) -> None:
    with op.batch_alter_table("team_events") as batch:
        batch.drop_constraint("ck_team_events_event", type_="check")
        batch.create_check_constraint("ck_team_events_event", f"event IN ({allowed})")


def upgrade() -> None:
    with op.batch_alter_table("team_memberships") as batch:
        batch.add_column(sa.Column("removed_by_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("removed_by_role", sa.String(length=16), nullable=True))
        batch.create_foreign_key(
            "fk_team_memberships_removed_by_id_users",
            "users",
            ["removed_by_id"],
            ["id"],
            ondelete="SET NULL",
        )
    _events(PREVIOUS + ", 'removed'")


def downgrade() -> None:
    # A recorded removal must survive a deployment rollback.
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM team_events WHERE event = 'removed'")):
        raise RuntimeError("Restore a backup to downgrade a database with recorded removals.")
    _events(PREVIOUS)
    with op.batch_alter_table("team_memberships") as batch:
        batch.drop_constraint("fk_team_memberships_removed_by_id_users", type_="foreignkey")
        batch.drop_column("removed_by_role")
        batch.drop_column("removed_by_id")

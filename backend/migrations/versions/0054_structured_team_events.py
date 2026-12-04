"""Make a team event its type and dates, with a private memo (#246).

A note's free text reached the team agent's model, the weekly report and its email. Words are no
longer read: the text becomes the supervisor's memo, shown only on their screen, and every reader
gets wording written from the type and dates. Notes written before this keep their dates and
type, are marked `legacy`, and keep their words as the memo; nothing is deleted. Two types join
the menu: offsite and workshop.

Revision ID: 0054
Revises: 0053
"""

import sqlalchemy as sa
from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None

BEFORE = ("deadline", "launch", "travel", "holiday", "reorganisation", "onboarding", "other")
AFTER = (*BEFORE[:-1], "offsite", "workshop", "other")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IS NULL OR {column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    with op.batch_alter_table("team_notes") as batch:
        batch.alter_column("text", new_column_name="memo", existing_type=sa.String(300))
        batch.add_column(
            sa.Column("legacy", sa.Boolean(), server_default=sa.false(), nullable=False)
        )
        batch.drop_constraint("ck_team_notes_category", type_="check")
        batch.create_check_constraint("ck_team_notes_category", _in("category", AFTER))
    with op.batch_alter_table("team_notes") as batch:
        batch.alter_column("memo", existing_type=sa.String(300), nullable=True)
    op.execute(sa.text("UPDATE team_notes SET legacy = :yes").bindparams(yes=True))


def downgrade() -> None:
    # The old column held words for every note: a note made since keeps its memo, or its type.
    op.execute(
        sa.text(
            "UPDATE team_notes SET memo = COALESCE(NULLIF(memo, ''), category, 'Team event') "
            "WHERE memo IS NULL OR memo = ''"
        )
    )
    op.execute(
        sa.text(
            "UPDATE team_notes SET category = 'other' WHERE category IN ('offsite', 'workshop')"
        )
    )
    with op.batch_alter_table("team_notes") as batch:
        batch.drop_constraint("ck_team_notes_category", type_="check")
        batch.create_check_constraint("ck_team_notes_category", _in("category", BEFORE))
        batch.drop_column("legacy")
        batch.alter_column(
            "memo", new_column_name="text", existing_type=sa.String(300), nullable=False
        )

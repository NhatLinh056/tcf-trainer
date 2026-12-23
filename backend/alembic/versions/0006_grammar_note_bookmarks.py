"""Add learner grammar note bookmarks (pin + personal notes)."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "grammar_note_bookmarks",
        sa.Column("note_id", sa.String(length=64), nullable=False),
        sa.Column("pinned", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["note_id"], ["grammar_notes.id"]),
        sa.PrimaryKeyConstraint("note_id"),
    )


def downgrade() -> None:
    op.drop_table("grammar_note_bookmarks")

"""Isolate exam and checkpoint attempts. Existing attempts stay unassigned."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "checkpoint_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("unit_id", sa.String(64), nullable=False),
        sa.Column("question_ids", sa.JSON(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("finished", sa.Boolean(), nullable=False),
    )
    op.add_column("attempts", sa.Column("session_id", sa.Integer(), nullable=True))
    op.create_unique_constraint("uq_attempt_session_question", "attempts",
                                ["mode", "session_id", "question_id"])


def downgrade() -> None:
    op.drop_constraint("uq_attempt_session_question", "attempts", type_="unique")
    op.drop_column("attempts", "session_id")
    op.drop_table("checkpoint_sessions")

"""phase 2: provenance, exam split, richer grammar notes, learning path

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-19

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROVENANCE_TABLES = ("passages", "questions", "dictations")


def upgrade() -> None:
    for table in PROVENANCE_TABLES:
        op.add_column(table, sa.Column("split", sa.String(length=8), nullable=False,
                                       server_default="practice"))
        op.add_column(table, sa.Column("exam_form", sa.String(length=4), nullable=True))
        op.add_column(table, sa.Column("source_info", sa.JSON(), nullable=True))
        op.create_index(f"ix_{table}_split", table, ["split"])
    op.add_column("questions", sa.Column("evidence", sa.Text(), nullable=True))
    op.add_column("questions", sa.Column("flagged", sa.Boolean(), nullable=False,
                                         server_default=sa.false()))
    op.add_column("dictations", sa.Column("audio_refs", sa.JSON(), nullable=True))

    op.add_column("grammar_notes", sa.Column("category", sa.String(length=16), nullable=False,
                                             server_default="grammar"))
    op.add_column("grammar_notes", sa.Column("order", sa.Integer(), nullable=False,
                                             server_default="0"))
    op.add_column("grammar_notes", sa.Column("examples", sa.JSON(), nullable=False,
                                             server_default="[]"))
    op.add_column("grammar_notes", sa.Column("pitfalls_vi", sa.Text(), nullable=True))

    op.create_table(
        "units",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("level", sa.String(length=2), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title_vi", sa.String(length=200), nullable=False),
        sa.Column("grammar_note_ids", sa.JSON(), nullable=False),
        sa.Column("theme", sa.String(length=64), nullable=False),
        sa.Column("format_focus", sa.String(length=16), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "exam_releases",
        sa.Column("form", sa.String(length=4), nullable=False),
        sa.Column("released_day", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("form"),
    )
    op.create_table(
        "question_flags",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["questions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_question_flags_question_id", "question_flags", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_question_flags_question_id", table_name="question_flags")
    op.drop_table("question_flags")
    op.drop_table("exam_releases")
    op.drop_table("units")
    for column in ("pitfalls_vi", "examples", "order", "category"):
        op.drop_column("grammar_notes", column)
    op.drop_column("dictations", "audio_refs")
    op.drop_column("questions", "flagged")
    op.drop_column("questions", "evidence")
    for table in PROVENANCE_TABLES:
        op.drop_index(f"ix_{table}_split", table_name=table)
        for column in ("source_info", "exam_form", "split"):
            op.drop_column(table, column)

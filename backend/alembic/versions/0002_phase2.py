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

    op.add_column("dictation_attempts", sa.Column("checks", sa.Integer(), nullable=False,
                                                  server_default="1"))
    op.add_column("dictation_attempts", sa.Column("revealed", sa.Boolean(), nullable=False,
                                                  server_default=sa.false()))
    op.add_column("dictation_attempts", sa.Column("final", sa.Boolean(), nullable=False,
                                                  server_default=sa.true()))


    op.create_table(
        "unit_progress",
        sa.Column("unit_id", sa.String(64), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_day", sa.Date()),
        sa.Column("finished_day", sa.Date()),
        sa.Column("best_score", sa.Float()),
    )
    op.create_table(
        "lesson_views",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("note_id", sa.String(64), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
    )
    op.create_index("ix_lesson_views_note_id", "lesson_views", ["note_id"])
    op.create_index("ix_lesson_views_day", "lesson_views", ["day"])
    op.create_table(
        "external_listening",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(200), nullable=False),
    )
    op.create_index("ix_external_listening_day", "external_listening", ["day"])
    op.create_table(
        "exam_sessions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("form", sa.String(4), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("attempt_floor", sa.Integer(), nullable=False),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON()),
    )


def downgrade() -> None:
    op.drop_table("exam_sessions")
    op.drop_table("external_listening")
    op.drop_table("lesson_views")
    op.drop_table("unit_progress")
    for column in ("final", "revealed", "checks"):
        op.drop_column("dictation_attempts", column)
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

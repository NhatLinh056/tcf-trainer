"""vocabulary: recordings of words by real people (Lingua Libre)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-20

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("vocab_entries", sa.Column("audio_ref", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("vocab_entries", "audio_ref")

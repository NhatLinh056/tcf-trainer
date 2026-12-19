"""Spaced-repetition cards (FSRS state) and the review log."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tcf.content.models import VocabEntry
from tcf.db import Base


class VocabCard(Base):
    __tablename__ = "vocab_cards"

    entry_id: Mapped[str] = mapped_column(
        ForeignKey("vocab_entries.id", ondelete="CASCADE"), primary_key=True
    )
    card: Mapped[dict[str, Any]] = mapped_column(JSON)
    due: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)

    entry: Mapped[VocabEntry] = relationship()


class VocabReview(Base):
    __tablename__ = "vocab_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(
        ForeignKey("vocab_entries.id", ondelete="CASCADE"), index=True
    )
    rating: Mapped[int] = mapped_column(Integer)
    day: Mapped[date] = mapped_column(Date, index=True)

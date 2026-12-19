"""Checked dictation sentences."""

from datetime import date

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class DictationAttempt(Base):
    """One try at a sentence: scored on its first check, then corrected until it ends.

    ``typed`` and ``accuracy`` are those of the first check; later checks only
    count up ``checks``. The try ends (``final``) when the sentence is right or
    the answer is revealed.
    """

    __tablename__ = "dictation_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dictation_id: Mapped[str] = mapped_column(ForeignKey("dictations.id"), index=True)
    sentence_index: Mapped[int] = mapped_column(Integer)
    typed: Mapped[str] = mapped_column(Text)
    accuracy: Mapped[float] = mapped_column(Float)
    day: Mapped[date] = mapped_column(Date, index=True)
    checks: Mapped[int] = mapped_column(Integer, default=1)
    revealed: Mapped[bool] = mapped_column(Boolean, default=False)
    final: Mapped[bool] = mapped_column(Boolean, default=False)

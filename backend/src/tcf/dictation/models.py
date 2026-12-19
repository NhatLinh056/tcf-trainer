"""Checked dictation sentences."""

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class DictationAttempt(Base):
    __tablename__ = "dictation_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dictation_id: Mapped[str] = mapped_column(ForeignKey("dictations.id"), index=True)
    sentence_index: Mapped[int] = mapped_column(Integer)
    typed: Mapped[str] = mapped_column(Text)
    accuracy: Mapped[float] = mapped_column(Float)
    day: Mapped[date] = mapped_column(Date, index=True)

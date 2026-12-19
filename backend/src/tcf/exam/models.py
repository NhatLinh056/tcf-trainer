"""Held-out exam forms: which forms have been taken (and so released to practice)."""

from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class ExamRelease(Base):
    """A form that has been taken; its items now belong to the practice pool."""

    __tablename__ = "exam_releases"

    form: Mapped[str] = mapped_column(String(4), primary_key=True)
    released_day: Mapped[date] = mapped_column(Date)

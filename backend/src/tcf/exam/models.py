"""Held-out exam forms: sittings, and which forms have been taken (released to practice)."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class ExamRelease(Base):
    """A form that has been taken; its items now belong to the practice pool."""

    __tablename__ = "exam_releases"

    form: Mapped[str] = mapped_column(String(4), primary_key=True)
    released_day: Mapped[date] = mapped_column(Date)


class ExamSession(Base):
    """One sitting of a mock exam. ``attempt_floor`` is the last attempt id before it
    started: only later exam-mode answers count."""

    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    form: Mapped[str] = mapped_column(String(4))
    day: Mapped[date] = mapped_column(Date)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt_floor: Mapped[int] = mapped_column(Integer)
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON)

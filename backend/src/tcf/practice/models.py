"""Answers to questions and the per-section / per-topic ratings they produce."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (UniqueConstraint("mode", "session_id", "question_id",
                                      name="uq_attempt_session_question"),)

    # Mode identifies the session table. Ordinary practice and legacy rows have no session.
    session_id: Mapped[int | None] = mapped_column(Integer)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    chosen: Mapped[int] = mapped_column(Integer)
    correct: Mapped[bool] = mapped_column(Boolean)
    mode: Mapped[str] = mapped_column(String(16))
    day: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SkillRating(Base):
    """User rating on the TCF scale; ``topic == ""`` is the rating of the whole section."""

    __tablename__ = "skill_ratings"

    section: Mapped[str] = mapped_column(String(16), primary_key=True)
    topic: Mapped[str] = mapped_column(String(64), primary_key=True, default="")
    rating: Mapped[float] = mapped_column(Float)

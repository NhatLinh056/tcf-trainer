"""Progress through the learning path, lessons read and listening done outside the app."""

from datetime import date

from sqlalchemy import JSON, Date, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class CheckpointSession(Base):
    __tablename__ = "checkpoint_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    unit_id: Mapped[str] = mapped_column(String(64))
    question_ids: Mapped[list[str]] = mapped_column(JSON)
    day: Mapped[date] = mapped_column(Date)
    finished: Mapped[bool] = mapped_column(default=False)


class UnitProgress(Base):
    """A unit the learner has started (``learning``) or finished (``passed``/``skipped``).

    ``skipped`` means the checkpoint was passed without studying the unit first.
    """

    __tablename__ = "unit_progress"

    unit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    started_day: Mapped[date | None] = mapped_column(Date)
    finished_day: Mapped[date | None] = mapped_column(Date)
    best_score: Mapped[float | None] = mapped_column(Float)


class LessonView(Base):
    __tablename__ = "lesson_views"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    note_id: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)


class ExternalListening(Base):
    """Minutes of listening done on another site (RFI, TV5Monde…), logged by the learner."""

    __tablename__ = "external_listening"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    minutes: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(200))

"""The single learner's settings."""

from datetime import date

from sqlalchemy import Boolean, Date, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class Profile(Base):
    __tablename__ = "profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    target_level: Mapped[str] = mapped_column(String(2), default="B1")
    exam_date: Mapped[date | None] = mapped_column(Date)
    daily_minutes: Mapped[int] = mapped_column(Integer, default=60)
    ignore_punct: Mapped[bool] = mapped_column(Boolean, default=True)
    ignore_accents: Mapped[bool] = mapped_column(Boolean, default=False)
    placement_done: Mapped[bool] = mapped_column(Boolean, default=False)

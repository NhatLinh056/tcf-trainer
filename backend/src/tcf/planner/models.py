"""The plan generated for each study day (stored so it stays stable during the day)."""

from datetime import date
from typing import Any

from sqlalchemy import JSON, Date
from sqlalchemy.orm import Mapped, mapped_column

from tcf.db import Base


class StudyDay(Base):
    __tablename__ = "study_days"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    plan: Mapped[list[dict[str, Any]]] = mapped_column(JSON)

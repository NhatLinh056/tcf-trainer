"""Today's plan, streak and extra practice."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.db import get_session
from tcf.dictation.models import DictationAttempt
from tcf.planner.service import get_plan, select_items, streak, tasks_with_progress
from tcf.practice.models import Attempt
from tcf.profile.router import thin_sections
from tcf.profile.service import get_profile

router = APIRouter(tags=["planner"])
SessionDep = Annotated[Session, Depends(get_session)]
Section = Literal["listening", "structures", "reading", "dictation"]


@router.get("/today")
def today(day: date, session: SessionDep) -> dict[str, Any]:
    profile = get_profile(session)
    tasks = tasks_with_progress(session, day)
    days_left = max(0, (profile.exam_date - day).days) if profile.exam_date else None
    return {
        "day": day, "days_left": days_left, "streak": streak(session, day), "tasks": tasks,
        "thin_sections": thin_sections(session, profile.target_level),
    }


@router.get("/practice/next")
def practice_next(
    section: Section, day: date, session: SessionDep,
    count: Annotated[int, Query(ge=1, le=50)] = 10,
) -> dict[str, list[str]]:
    exclude = {i for t in get_plan(session, day) for i in t["item_ids"]}
    exclude |= set(session.scalars(select(Attempt.question_id).where(Attempt.day == day)))
    exclude |= set(session.scalars(
        select(DictationAttempt.dictation_id).where(DictationAttempt.day == day)))
    return {"item_ids": select_items(session, section, count, day, exclude, salt="extra")}

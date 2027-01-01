"""Today's plan, streak and extra practice."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.models import Passage, Question
from tcf.content.pool import practice_filter
from tcf.db import get_session
from tcf.dictation.models import DictationAttempt
from tcf.exam.service import suggest_exam
from tcf.planner.service import (
    PracticeStatus,
    external_minutes,
    get_plan,
    practice_filters,
    regenerate_plan,
    select_items,
    streak,
    tasks_with_progress,
)
from tcf.practice.models import Attempt
from tcf.profile.router import thin_sections
from tcf.profile.service import get_profile

router = APIRouter(tags=["planner"])
SessionDep = Annotated[Session, Depends(get_session)]
Section = Literal["listening", "structures", "reading", "dictation"]


class DayIn(BaseModel):
    day: date


class FormatCount(BaseModel):
    format: str
    count: int


class FilterBucket(BaseModel):
    value: str
    count: int


class PracticeFiltersOut(BaseModel):
    levels: list[FilterBucket]
    formats: list[FilterBucket]
    topics: list[FilterBucket]
    unseen_count: int
    mistake_count: int
    bookmarked_count: int


def _today_payload(session: Session, day: date) -> dict[str, Any]:
    profile = get_profile(session)
    tasks = tasks_with_progress(session, day)
    days_left = max(0, (profile.exam_date - day).days) if profile.exam_date else None
    return {
        "day": day, "days_left": days_left, "streak": streak(session, day), "tasks": tasks,
        "thin_sections": thin_sections(session, profile.target_level),
        "external_listening_minutes": external_minutes(session, day),
        "exam_suggestion": suggest_exam(session, day, days_left),
    }


@router.get("/today")
def today(day: date, session: SessionDep) -> dict[str, Any]:
    return _today_payload(session, day)


@router.post("/today/regenerate")
def today_regenerate(body: DayIn, session: SessionDep) -> dict[str, Any]:
    regenerate_plan(session, body.day)
    return _today_payload(session, body.day)


@router.get("/practice/formats", response_model=list[FormatCount])
def practice_formats(
    section: Literal["listening", "reading"], session: SessionDep
) -> list[FormatCount]:
    if section == "reading":
        reading_rows = session.execute(
            select(Passage.format, func.count(Passage.id))
            .where(practice_filter(Passage))
            .group_by(Passage.format)
            .order_by(func.count(Passage.id).desc(), Passage.format)
        ).all()
        return [FormatCount(format=str(fmt), count=int(cnt)) for fmt, cnt in reading_rows if fmt]
    listening_rows = session.execute(
        select(Question.format, func.count(Question.id))
        .where(
            practice_filter(Question),
            Question.section == "listening",
            Question.format.is_not(None),
        )
        .group_by(Question.format)
        .order_by(func.count(Question.id).desc(), Question.format)
    ).all()
    return [FormatCount(format=str(fmt), count=int(cnt)) for fmt, cnt in listening_rows if fmt]


@router.get("/practice/filters", response_model=PracticeFiltersOut)
def get_practice_filters(
    section: Literal["listening", "structures", "reading"], session: SessionDep
) -> PracticeFiltersOut:
    return PracticeFiltersOut(**practice_filters(session, section))


@router.get("/practice/next")
def practice_next(
    section: Section,
    day: date,
    session: SessionDep,
    count: Annotated[int, Query(ge=1, le=50)] = 10,
    format: str | None = None,
    level: Literal["A1", "A2", "B1", "B2", "C1", "C2"] | None = None,
    topic: str | None = None,
    status: PracticeStatus = "all",
) -> dict[str, list[str]]:
    custom = bool(format or level or topic or status != "all")
    exclude = set() if custom else {i for t in get_plan(session, day) for i in t["item_ids"]}
    if status not in ("mistakes", "bookmarked"):
        exclude |= set(session.scalars(select(Attempt.question_id).where(Attempt.day == day)))
    exclude |= set(session.scalars(
        select(DictationAttempt.dictation_id).where(DictationAttempt.day == day)))
    return {
        "item_ids": select_items(
            session,
            section,
            count,
            day,
            exclude,
            salt="extra",
            fmt=format,
            level=level,
            topic=topic,
            status=status,
        )
    }

"""Answer questions and read progress statistics."""

from collections import Counter
from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Question
from tcf.db import get_session
from tcf.exam.models import ExamSession
from tcf.exam.router import SectionResult
from tcf.practice.models import Attempt
from tcf.practice.service import Mode, record_attempt, summary
from tcf.profile.service import get_profile
from tcf.rating import level_threshold

router = APIRouter(tags=["practice"])
SessionDep = Annotated[Session, Depends(get_session)]


class AttemptIn(BaseModel):
    question_id: str
    chosen: int = Field(ge=0, le=3)
    mode: Mode = "practice"
    session_id: int | None = Field(default=None, gt=0)
    day: date


class AttemptOut(BaseModel):
    correct: bool
    answer: int
    explanation_vi: str
    transcript: list[dict[str, Any]] | None
    evidence: str | None = None
    grammar_note_id: str | None
    section_rating: float


@router.post("/attempts", response_model=AttemptOut)
def post_attempt(body: AttemptIn, session: SessionDep) -> AttemptOut:
    result = record_attempt(session, body.question_id, body.chosen, body.mode, body.day,
                            body.session_id)
    return AttemptOut(**asdict(result))


@router.get("/stats/summary")
def get_summary(day: date, session: SessionDep) -> dict[str, Any]:
    return summary(session, day)


class Week(BaseModel):
    start: date
    end: date
    correct: int = 0
    total: int = 0


class Topic(BaseModel):
    section: str
    topic: str
    correct: int
    total: int


class Sitting(BaseModel):
    day: date
    form: str
    sections: list[SectionResult]


class Progress(BaseModel):
    target_level: str
    target_score: int
    weeks: list[Week]
    topics: list[Topic]
    exams: list[Sitting]


@router.get("/stats/progress")
def progress(day: date, session: SessionDep) -> Progress:
    start = day - timedelta(days=27)
    weeks = [Week(start=start + timedelta(days=i), end=start + timedelta(days=i + 6))
             for i in range(0, 28, 7)]
    totals: Counter[tuple[str, str]] = Counter()
    errors: Counter[tuple[str, str]] = Counter()
    for d, right, section, topic in session.execute(
        select(Attempt.day, Attempt.correct, Question.section,
               func.coalesce(GrammarNote.title, Question.topic))
        .join(Question, Question.id == Attempt.question_id)
        .outerjoin(GrammarNote, GrammarNote.id == Question.grammar_note_id)
        .where(Attempt.mode == "practice", Attempt.day.between(start, day))
    ):
        week = weeks[(d - start).days // 7]
        week.total += 1
        week.correct += int(right)
        totals[section, topic] += 1
        if not right:
            errors[section, topic] += 1

    weakest = sorted(errors, key=lambda k: (-errors[k], -errors[k] / totals[k], k))[:5]
    topics = [Topic(section=k[0], topic=k[1], correct=totals[k] - errors[k], total=totals[k])
              for k in weakest]
    exams = [
        Sitting(day=e.day, form=e.form, sections=e.result["sections"])
        for e in session.scalars(select(ExamSession).where(
            ExamSession.finished_at.is_not(None), ExamSession.day <= day,
        ).order_by(ExamSession.day.desc(), ExamSession.id.desc()))
        if e.result and e.result.get("sections")
    ]
    target = get_profile(session).target_level
    return Progress(target_level=target, target_score=level_threshold(target),
                    weeks=weeks, topics=topics, exams=exams)

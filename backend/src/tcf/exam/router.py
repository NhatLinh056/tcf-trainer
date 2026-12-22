"""Mock exam routes: list forms, start a sitting, finish and score it."""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tcf.config import Settings, get_settings
from tcf.content.router import QuestionOut
from tcf.db import get_session
from tcf.exam.models import ExamSession
from tcf.exam.service import (
    abandon_exam,
    active_exam,
    exam_review,
    finish_exam,
    list_forms,
    start_exam,
)

router = APIRouter(tags=["exam"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class DayIn(BaseModel):
    day: date


class ExamForm(BaseModel):
    form: str
    counts: dict[str, int]
    taken: bool
    released: bool


class ExamSectionOut(BaseModel):
    section: str
    minutes: int
    question_ids: list[str]


class ExamStartOut(BaseModel):
    session_id: int
    form: str
    sections: list[ExamSectionOut]


class SectionResult(BaseModel):
    section: str
    total: int
    answered: int
    correct: int
    score: int
    se: int
    level: str


class ExamResultOut(BaseModel):
    session_id: int
    form: str
    sections: list[SectionResult]


class ActiveExamOut(BaseModel):
    session_id: int
    form: str
    day: date
    started_at: datetime
    sections: list[ExamSectionOut]
    answered_ids: list[str]


class ReviewResultOut(BaseModel):
    correct: bool
    answer: int
    explanation_vi: str
    transcript: list[dict[str, Any]] | None
    evidence: str | None = None
    grammar_note_id: str | None
    section_rating: float


class ExamReviewItemOut(BaseModel):
    question: QuestionOut
    chosen: int
    result: ReviewResultOut


@router.get("/exams", response_model=list[ExamForm])
def get_exams(session: SessionDep) -> list[dict[str, Any]]:
    return list_forms(session)


@router.get("/exams/active", response_model=ActiveExamOut | None)
def get_active_exam(session: SessionDep) -> dict[str, Any] | None:
    return active_exam(session)


@router.get("/exams/{session_id}/review", response_model=list[ExamReviewItemOut])
def get_exam_review(
    session_id: int, session: SessionDep, settings: SettingsDep
) -> list[dict[str, Any]]:
    exam = session.get(ExamSession, session_id)
    if exam is None:
        raise HTTPException(404, "Exam session not found")
    if exam.finished_at is None:
        raise HTTPException(409, "Exam has not been finished yet")
    return exam_review(session, exam, settings.audio_dir)


@router.delete("/exams/{session_id}", status_code=204)
def delete_exam(session_id: int, session: SessionDep) -> Response:
    exam = session.get(ExamSession, session_id, with_for_update=True)
    if exam is None:
        raise HTTPException(404, "Exam session not found")
    if exam.finished_at is not None:
        raise HTTPException(409, "Cannot delete a finished exam")
    abandon_exam(session, exam)
    return Response(status_code=204)


@router.post("/exams/{form}/start", response_model=ExamStartOut)
def post_start(form: str, body: DayIn, session: SessionDep) -> ExamStartOut:
    try:
        exam, sections = start_exam(session, form, body.day)
    except LookupError:
        raise HTTPException(404, "Exam form not found") from None
    return ExamStartOut(session_id=exam.id, form=exam.form,
                        sections=[ExamSectionOut(**s) for s in sections])


@router.post("/exams/{session_id}/finish", response_model=ExamResultOut)
def post_finish(session_id: int, body: DayIn, session: SessionDep) -> dict[str, Any]:
    exam = session.get(ExamSession, session_id, with_for_update=True)
    if exam is None:
        raise HTTPException(404, "Exam session not found")
    if exam.finished_at is not None:
        raise HTTPException(409, "This exam has already been finished")
    return finish_exam(session, exam, body.day)

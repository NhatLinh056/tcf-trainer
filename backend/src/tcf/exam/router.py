"""Mock exam routes: list forms, start a sitting, finish and score it."""

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from tcf.db import get_session
from tcf.exam.models import ExamSession
from tcf.exam.service import finish_exam, list_forms, start_exam

router = APIRouter(tags=["exam"])
SessionDep = Annotated[Session, Depends(get_session)]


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


@router.get("/exams", response_model=list[ExamForm])
def get_exams(session: SessionDep) -> list[dict[str, Any]]:
    return list_forms(session)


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

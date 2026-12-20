"""Answer questions and read progress statistics."""

from dataclasses import asdict
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tcf.db import get_session
from tcf.practice.service import Mode, record_attempt, summary

router = APIRouter(tags=["practice"])
SessionDep = Annotated[Session, Depends(get_session)]


class AttemptIn(BaseModel):
    question_id: str
    chosen: int = Field(ge=0, le=3)
    mode: Mode = "practice"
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
    result = record_attempt(session, body.question_id, body.chosen, body.mode, body.day)
    return AttemptOut(**asdict(result))


@router.get("/stats/summary")
def get_summary(day: date, session: SessionDep) -> dict[str, Any]:
    return summary(session, day)

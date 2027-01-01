"""Learning path routes: the path, checkpoints, lessons read and outside listening."""

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Unit
from tcf.db import get_session
from tcf.path.models import CheckpointSession, ExternalListening, LessonView
from tcf.path.service import (
    CHECKPOINT_SIZE,
    checkpoint_ids,
    checkpoint_ready,
    current_unit,
    finish_checkpoint,
    learner_start_level,
    pace,
    path_units,
    start_unit,
)
from tcf.profile.service import get_profile

router = APIRouter(tags=["path"])
SessionDep = Annotated[Session, Depends(get_session)]


class UnitOut(BaseModel):
    id: str
    level: str
    order: int
    title_vi: str
    theme: str
    grammar_note_ids: list[str]
    format_focus: str | None
    status: str
    best_score: float | None
    ready: bool = False  # enough practice for the checkpoint; only ever true for the current unit


class PaceOut(BaseModel):
    units_left: int
    weeks_needed: int
    weeks_left: float | None
    per_week: float | None
    warning: str | None


class PathOut(BaseModel):
    start_level: str
    target_level: str
    units: list[UnitOut]
    pace: PaceOut


class CheckpointOut(BaseModel):
    unit_id: str
    question_ids: list[str]


class StartedCheckpoint(CheckpointOut):
    session_id: int | None


class CheckpointIn(BaseModel):
    session_id: int
    question_ids: list[str] = Field(min_length=CHECKPOINT_SIZE, max_length=CHECKPOINT_SIZE)
    day: date


class CheckpointResultOut(BaseModel):
    score: float
    passed: bool
    status: str


class DayIn(BaseModel):
    day: date


class ExternalIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    day: date
    minutes: int = Field(ge=1, le=300)
    source: str = Field(min_length=1, max_length=200)


def _unit(session: Session, unit_id: str) -> Unit:
    unit = session.get(Unit, unit_id)
    if unit is None or not unit.active:
        raise HTTPException(404, "Unit not found")
    return unit


@router.get("/path", response_model=PathOut)
def get_path(day: date, session: SessionDep) -> PathOut:
    units = [
        UnitOut(id=v.unit.id, level=v.unit.level, order=v.unit.order, title_vi=v.unit.title_vi,
                theme=v.unit.theme, grammar_note_ids=v.unit.grammar_note_ids,
                format_focus=v.unit.format_focus, status=v.status, best_score=v.best_score,
                ready=v.status == "current" and checkpoint_ready(session, v.unit, day))
        for v in path_units(session)
    ]
    p = pace(session, day)
    return PathOut(start_level=learner_start_level(session),
                   target_level=get_profile(session).target_level, units=units,
                   pace=PaceOut(**vars(p)))


@router.get("/units/{unit_id}/checkpoint", response_model=CheckpointOut)
def get_checkpoint(unit_id: str, day: date, session: SessionDep) -> CheckpointOut:
    unit = _unit(session, unit_id)
    return CheckpointOut(unit_id=unit.id, question_ids=checkpoint_ids(session, unit, day))


@router.post("/units/{unit_id}/checkpoint/start")
def start_checkpoint(unit_id: str, body: DayIn, session: SessionDep) -> StartedCheckpoint:
    ids = checkpoint_ids(session, _unit(session, unit_id), body.day)
    if len(ids) != CHECKPOINT_SIZE:
        return StartedCheckpoint(unit_id=unit_id, session_id=None, question_ids=[])
    test = CheckpointSession(unit_id=unit_id, day=body.day, question_ids=ids)
    session.add(test)
    session.commit()
    return StartedCheckpoint(unit_id=unit_id, session_id=test.id, question_ids=ids)


@router.post("/units/{unit_id}/checkpoint", response_model=CheckpointResultOut)
def post_checkpoint(unit_id: str, body: CheckpointIn, session: SessionDep) -> CheckpointResultOut:
    _unit(session, unit_id)
    result = finish_checkpoint(session, unit_id, body.question_ids, body.day, body.session_id)
    return CheckpointResultOut(score=result.score, passed=result.passed, status=result.status)


@router.post("/lessons/{note_id}/done")
def lesson_done(note_id: str, body: DayIn, session: SessionDep) -> dict[str, Any]:
    note = session.get(GrammarNote, note_id)
    if note is None or not note.active:
        raise HTTPException(404, "Lesson not found")
    seen = session.scalar(select(LessonView.id).where(LessonView.note_id == note_id,
                                                      LessonView.day == body.day))
    if seen is None:
        session.add(LessonView(note_id=note_id, day=body.day))
    unit = current_unit(session)
    started = None
    if unit is not None and note_id in unit.grammar_note_ids:
        start_unit(session, unit.id, body.day)
        started = unit.id
    session.commit()
    return {"note_id": note_id, "started_unit_id": started}


@router.post("/external-listening")
def external_listening(body: ExternalIn, session: SessionDep) -> dict[str, int]:
    row = ExternalListening(day=body.day, minutes=body.minutes, source=body.source)
    session.add(row)
    session.commit()
    return {"id": row.id}

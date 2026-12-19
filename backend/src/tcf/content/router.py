"""Read-only access to content: questions (without answers), passages, notes, coverage."""

from collections import defaultdict
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.urls import audio_url_for
from tcf.config import Settings, get_settings
from tcf.content.models import Dictation, GrammarNote, Passage, Question, QuestionFlag, VocabEntry
from tcf.content.pool import practice_filter
from tcf.db import get_session

router = APIRouter(tags=["content"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class PassageOut(BaseModel):
    id: str
    level: str
    topic: str
    format: str
    title: str
    text: str
    question_ids: list[str]


class QuestionOut(BaseModel):
    id: str
    section: str
    level: str
    topic: str
    prompt: str
    options: list[str]
    format: str | None
    audio_url: str | None
    passage: PassageOut | None


class GrammarNoteOut(BaseModel):
    id: str
    level: str
    title: str
    body_md: str


def passage_out(passage: Passage) -> PassageOut:
    return PassageOut(
        id=passage.id, level=passage.level, topic=passage.topic, format=passage.format,
        title=passage.title, text=passage.text,
        question_ids=[q.id for q in passage.questions if q.active],
    )


def get_active_question(session: Session, question_id: str) -> Question:
    question = session.get(Question, question_id)
    if question is None or not question.active:
        raise HTTPException(404, "Question not found")
    return question


@router.get("/questions/{question_id}", response_model=QuestionOut)
def get_question(question_id: str, session: SessionDep, settings: SettingsDep) -> QuestionOut:
    q = get_active_question(session, question_id)
    return QuestionOut(
        id=q.id, section=q.section, level=q.level, topic=q.topic, prompt=q.prompt,
        options=q.options, format=q.format,
        audio_url=audio_url_for(q.audio_key, settings.audio_dir),
        passage=passage_out(q.passage) if q.passage else None,
    )


class FlagIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)
    day: date


@router.post("/questions/{question_id}/flag")
def flag_question(question_id: str, body: FlagIn, session: SessionDep) -> dict[str, str]:
    """Hide a question the learner believes is wrong; a later fix clears the flag by hand."""
    question = get_active_question(session, question_id)
    question.flagged = True
    session.add(QuestionFlag(question_id=question.id, reason=body.reason, day=body.day))
    session.commit()
    return {"status": "flagged"}


@router.get("/passages/{passage_id}", response_model=PassageOut)
def get_passage(passage_id: str, session: SessionDep) -> PassageOut:
    passage = session.get(Passage, passage_id)
    if passage is None or not passage.active:
        raise HTTPException(404, "Passage not found")
    return passage_out(passage)


@router.get("/grammar-notes/{note_id}", response_model=GrammarNoteOut)
def get_grammar_note(note_id: str, session: SessionDep) -> GrammarNoteOut:
    note = session.get(GrammarNote, note_id)
    if note is None or not note.active:
        raise HTTPException(404, "Grammar note not found")
    return GrammarNoteOut(id=note.id, level=note.level, title=note.title, body_md=note.body_md)


def coverage(session: Session) -> dict[str, dict[str, int]]:
    """Active item counts per section and level (dictation counts sentences)."""
    out: dict[str, dict[str, int]] = defaultdict(dict)
    counts: dict[tuple[str, str], int] = defaultdict(int)
    for section, level in session.execute(
        select(Question.section, Question.level).where(practice_filter(Question))
    ):
        counts[(section, level)] += 1
    for sentences, level in session.execute(
        select(Dictation.sentences, Dictation.level).where(practice_filter(Dictation))
    ):
        counts[("dictation", level)] += len(sentences)
    for (level,) in session.execute(
        select(VocabEntry.level).where(VocabEntry.active.is_(True),
                                       VocabEntry.source == "content")
    ):
        counts[("vocab", level)] += 1
    for (section, level), n in sorted(counts.items()):
        out[section][level] = n
    for section in ("listening", "structures", "reading", "dictation", "vocab"):
        out.setdefault(section, {})
    return dict(out)


@router.get("/content/coverage")
def get_coverage(session: SessionDep) -> dict[str, Any]:
    return coverage(session)

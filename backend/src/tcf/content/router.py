"""Read-only access to content: questions (without answers), passages, notes, coverage."""

from collections import defaultdict
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.urls import audio_url_for
from tcf.config import Settings, get_settings
from tcf.content.models import (
    Dictation,
    GrammarNote,
    Passage,
    Question,
    QuestionBookmark,
    QuestionFlag,
    Unit,
    VocabEntry,
)
from tcf.content.pool import practice_filter
from tcf.db import get_session

router = APIRouter(tags=["content"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class SourceCredit(BaseModel):
    """Where an adapted text comes from, as its licence asks to credit it."""

    name: str
    url: str
    licence: str
    author: str | None = None


class PassageOut(BaseModel):
    id: str
    level: str
    topic: str
    format: str
    title: str
    text: str
    question_ids: list[str]
    source: SourceCredit | None = None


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
    bookmarked: bool = False
    bookmark_note: str | None = None


class ExampleOut(BaseModel):
    fr: str
    vi: str
    audio_url: str | None


class GrammarNoteOut(BaseModel):
    id: str
    level: str
    title: str
    body_md: str
    category: str
    examples: list[ExampleOut]
    pitfalls_vi: str | None
    quick_check_ids: list[str]


class GrammarNoteSummary(BaseModel):
    id: str
    level: str
    title: str
    category: str
    unit_ids: list[str]
    read: bool


def passage_out(passage: Passage) -> PassageOut:
    return PassageOut(
        id=passage.id, level=passage.level, topic=passage.topic, format=passage.format,
        title=passage.title, text=passage.text,
        question_ids=[q.id for q in passage.questions if q.active],
        source=SourceCredit.model_validate(passage.source_info) if passage.source_info else None,
    )


def get_active_question(session: Session, question_id: str) -> Question:
    question = session.get(Question, question_id)
    if question is None or not question.active:
        raise HTTPException(404, "Question not found")
    return question


class FlaggedQuestionOut(BaseModel):
    question_id: str
    section: str
    level: str
    prompt: str
    reason: str | None = None
    day: date | None = None


@router.get("/questions/flags", response_model=list[FlaggedQuestionOut])
def list_flagged_questions(session: SessionDep) -> list[FlaggedQuestionOut]:
    questions = list(session.scalars(
        select(Question).where(Question.flagged.is_(True)).order_by(Question.id)
    ))
    if not questions:
        return []
    latest: dict[str, QuestionFlag] = {}
    for flag in session.scalars(
        select(QuestionFlag)
        .where(QuestionFlag.question_id.in_([q.id for q in questions]))
        .order_by(QuestionFlag.id)
    ):
        latest[flag.question_id] = flag
    return [
        FlaggedQuestionOut(
            question_id=q.id,
            section=q.section,
            level=q.level,
            prompt=q.prompt,
            reason=latest[q.id].reason if q.id in latest else None,
            day=latest[q.id].day if q.id in latest else None,
        )
        for q in questions
    ]


@router.delete("/questions/{question_id}/flag", status_code=204)
def unflag_question(question_id: str, session: SessionDep) -> Response:
    question = session.get(Question, question_id)
    if question is None:
        raise HTTPException(404, "Question not found")
    question.flagged = False
    session.commit()
    return Response(status_code=204)


class BookmarkIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    note: str = Field(default="", max_length=1000)
    day: date


class BookmarkOut(BaseModel):
    question_id: str
    section: str
    level: str
    topic: str
    format: str | None = None
    prompt: str
    note: str
    day: date
    grammar_note_id: str | None = None
    grammar_note_title: str | None = None


@router.get("/bookmarks", response_model=list[BookmarkOut])
def list_bookmarks(
    session: SessionDep,
    section: Literal["listening", "structures", "reading"] | None = None,
    level: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[BookmarkOut]:
    stmt = (
        select(QuestionBookmark, Question, GrammarNote.title)
        .join(Question, Question.id == QuestionBookmark.question_id)
        .outerjoin(GrammarNote, GrammarNote.id == Question.grammar_note_id)
        .where(practice_filter(Question))
        .order_by(QuestionBookmark.day.desc(), QuestionBookmark.question_id)
    )
    if section is not None:
        stmt = stmt.where(Question.section == section)
    if level is not None:
        stmt = stmt.where(Question.level == level)
    rows = session.execute(stmt.limit(limit)).all()
    return [
        BookmarkOut(
            question_id=q.id,
            section=q.section,
            level=q.level,
            topic=q.topic,
            format=q.format,
            prompt=q.prompt,
            note=bm.note,
            day=bm.day,
            grammar_note_id=q.grammar_note_id,
            grammar_note_title=note_title,
        )
        for bm, q, note_title in rows
    ]


@router.put("/questions/{question_id}/bookmark")
def upsert_bookmark(
    question_id: str, body: BookmarkIn, session: SessionDep
) -> dict[str, str]:
    question = get_active_question(session, question_id)
    bm = session.get(QuestionBookmark, question.id)
    if bm is None:
        session.add(QuestionBookmark(question_id=question.id, note=body.note, day=body.day))
    else:
        bm.note = body.note
        bm.day = body.day
    session.commit()
    return {"status": "bookmarked", "note": body.note}


@router.delete("/questions/{question_id}/bookmark", status_code=204)
def delete_bookmark(question_id: str, session: SessionDep) -> Response:
    question = session.get(Question, question_id)
    if question is None:
        raise HTTPException(404, "Question not found")
    bm = session.get(QuestionBookmark, question_id)
    if bm is not None:
        session.delete(bm)
        session.commit()
    return Response(status_code=204)


@router.get("/questions/{question_id}", response_model=QuestionOut)
def get_question(question_id: str, session: SessionDep, settings: SettingsDep) -> QuestionOut:
    q = get_active_question(session, question_id)
    bm = session.get(QuestionBookmark, q.id)
    return QuestionOut(
        id=q.id, section=q.section, level=q.level, topic=q.topic, prompt=q.prompt,
        options=q.options, format=q.format,
        audio_url=audio_url_for(q.audio_key, settings.audio_dir),
        passage=passage_out(q.passage) if q.passage else None,
        bookmarked=bm is not None,
        bookmark_note=(bm.note or None) if bm is not None else None,
    )


class FlagIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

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


_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


@router.get("/grammar-notes", response_model=list[GrammarNoteSummary])
def list_grammar_notes(session: SessionDep) -> list[GrammarNoteSummary]:
    """Grammar notes in learning-path order, then notes outside the path by level;
    strategy tips last."""
    from tcf.path.models import LessonView

    units = sorted(session.scalars(select(Unit).where(Unit.active.is_(True))),
                   key=lambda u: (_LEVELS.index(u.level), u.order, u.id))
    rank: dict[str, int] = {}
    unit_ids: dict[str, list[str]] = defaultdict(list)
    for unit in units:
        for note_id in unit.grammar_note_ids:
            rank.setdefault(note_id, len(rank))
            unit_ids[note_id].append(unit.id)
    read = set(session.scalars(select(LessonView.note_id)))
    notes = session.scalars(select(GrammarNote).where(GrammarNote.active.is_(True))).all()
    def key(n: GrammarNote) -> tuple[bool, int, int, int, str]:
        if n.category == "strategy":  # tips: their own 1..n order, whatever the level
            return (True, 0, 0, n.order, n.id)
        return (False, rank.get(n.id, len(rank)), _LEVELS.index(n.level), n.order, n.id)

    notes = sorted(notes, key=key)
    return [GrammarNoteSummary(id=n.id, level=n.level, title=n.title, category=n.category,
                               unit_ids=unit_ids.get(n.id, []), read=n.id in read)
            for n in notes]


@router.get("/grammar-notes/{note_id}", response_model=GrammarNoteOut)
def get_grammar_note(note_id: str, session: SessionDep, settings: SettingsDep) -> GrammarNoteOut:
    note = session.get(GrammarNote, note_id)
    if note is None or not note.active:
        raise HTTPException(404, "Grammar note not found")
    quick_checks = session.scalars(
        select(Question.id).where(practice_filter(Question), Question.grammar_note_id == note.id,
                                  Question.format == "quick_check").order_by(Question.id)
    ).all()
    return GrammarNoteOut(
        id=note.id, level=note.level, title=note.title, body_md=note.body_md,
        category=note.category, pitfalls_vi=note.pitfalls_vi, quick_check_ids=list(quick_checks),
        examples=[ExampleOut(fr=ex["fr"], vi=ex["vi"],
                             audio_url=audio_url_for(ex.get("audio_key"), settings.audio_dir))
                  for ex in note.examples],
    )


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

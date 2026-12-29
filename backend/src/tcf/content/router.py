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
    GrammarNoteBookmark,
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


class RelatedQuestionOut(BaseModel):
    question_id: str
    section: str
    level: str
    prompt: str
    wrong_count: int = 0
    bookmarked: bool = False
    bookmark_note: str = ""


class GrammarNoteOut(BaseModel):
    id: str
    level: str
    title: str
    body_md: str
    category: str
    examples: list[ExampleOut]
    pitfalls_vi: str | None
    quick_check_ids: list[str]
    pinned: bool = False
    personal_note: str = ""
    last_reviewed_day: date | None = None
    related_questions: list[RelatedQuestionOut] = []


class GrammarNoteSummary(BaseModel):
    id: str
    level: str
    title: str
    category: str
    unit_ids: list[str]
    read: bool
    body_md: str = ""
    pitfalls_vi: str | None = None
    examples: list[ExampleOut] = []
    pinned: bool = False
    personal_note: str = ""
    last_reviewed_day: date | None = None
    quick_check_count: int = 0


class GrammarNoteBookmarkIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pinned: bool = True
    note: str = Field(default="", max_length=2000)
    day: date


class RefresherOut(BaseModel):
    stale_note_ids: list[str]
    question_ids: list[str]
    question_note_ids: dict[str, str]
    note_titles: dict[str, str]


class RefresherCompleteIn(BaseModel):
    note_ids: list[str] = Field(default_factory=list, max_length=50)
    day: date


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
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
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
def list_grammar_notes(session: SessionDep, settings: SettingsDep) -> list[GrammarNoteSummary]:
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

    last_reviewed: dict[str, date] = {}
    for note_id, view_day in session.execute(select(LessonView.note_id, LessonView.day)):
        if note_id not in last_reviewed or view_day > last_reviewed[note_id]:
            last_reviewed[note_id] = view_day

    bookmarks = {
        b.note_id: b for b in session.scalars(select(GrammarNoteBookmark))
    }
    qc_counts: dict[str, int] = defaultdict(int)
    for (gid,) in session.execute(
        select(Question.grammar_note_id).where(
            practice_filter(Question),
            Question.grammar_note_id.is_not(None),
            Question.format == "quick_check",
        )
    ):
        if gid is not None:
            qc_counts[gid] += 1

    notes = session.scalars(select(GrammarNote).where(GrammarNote.active.is_(True))).all()

    def key(n: GrammarNote) -> tuple[bool, int, int, int, str]:
        if n.category == "strategy":  # tips: their own 1..n order, whatever the level
            return (True, 0, 0, n.order, n.id)
        return (False, rank.get(n.id, len(rank)), _LEVELS.index(n.level), n.order, n.id)

    notes = sorted(notes, key=key)
    out: list[GrammarNoteSummary] = []
    for n in notes:
        bm = bookmarks.get(n.id)
        out.append(GrammarNoteSummary(
            id=n.id,
            level=n.level,
            title=n.title,
            category=n.category,
            unit_ids=unit_ids.get(n.id, []),
            read=n.id in last_reviewed,
            body_md=n.body_md,
            pitfalls_vi=n.pitfalls_vi,
            examples=[
                ExampleOut(
                    fr=ex["fr"],
                    vi=ex["vi"],
                    audio_url=audio_url_for(ex.get("audio_key"), settings.audio_dir),
                )
                for ex in n.examples
            ],
            pinned=bool(bm.pinned) if bm is not None else False,
            personal_note=bm.note if bm is not None else "",
            last_reviewed_day=last_reviewed.get(n.id),
            quick_check_count=qc_counts.get(n.id, 0),
        ))
    return out


_STALE_DAYS = 14


@router.get("/grammar-notes/refresher", response_model=RefresherOut)
def get_grammar_refresher(
    session: SessionDep,
    day: date,
    count: Annotated[int, Query(ge=1, le=15)] = 5,
) -> RefresherOut:
    """Pick quick-check questions from read grammar notes, prioritizing notes untouched 14+ days."""
    from tcf.path.models import LessonView

    notes = {
        n.id: n
        for n in session.scalars(
            select(GrammarNote).where(
                GrammarNote.active.is_(True),
                GrammarNote.category != "strategy",
            )
        )
    }
    if not notes:
        return RefresherOut(
            stale_note_ids=[], question_ids=[], question_note_ids={}, note_titles={}
        )

    last_reviewed: dict[str, date] = {}
    for note_id, view_day in session.execute(select(LessonView.note_id, LessonView.day)):
        if note_id in notes and (note_id not in last_reviewed or view_day > last_reviewed[note_id]):
            last_reviewed[note_id] = view_day

    if not last_reviewed:
        return RefresherOut(
            stale_note_ids=[], question_ids=[], question_note_ids={}, note_titles={}
        )

    ordered_read = sorted(last_reviewed.items(), key=lambda item: (item[1], item[0]))
    stale_note_ids = [
        nid for nid, last_day in ordered_read if (day - last_day).days >= _STALE_DAYS
    ]

    qc_by_note: dict[str, list[str]] = defaultdict(list)
    for qid, gid in session.execute(
        select(Question.id, Question.grammar_note_id)
        .where(
            practice_filter(Question),
            Question.grammar_note_id.in_(list(last_reviewed)),
            Question.format == "quick_check",
        )
        .order_by(Question.id)
    ):
        if gid is not None:
            qc_by_note[gid].append(qid)

    # Round-robin across read notes (oldest reviewed first) for broad recall.
    selected: list[str] = []
    q_to_note: dict[str, str] = {}
    titles: dict[str, str] = {}
    round_idx = 0
    while len(selected) < count:
        progressed = False
        for nid, _last_day in ordered_read:
            pool = qc_by_note.get(nid, [])
            if round_idx < len(pool):
                qid = pool[round_idx]
                selected.append(qid)
                q_to_note[qid] = nid
                titles[nid] = notes[nid].title
                progressed = True
                if len(selected) >= count:
                    break
        if not progressed:
            break
        round_idx += 1

    return RefresherOut(
        stale_note_ids=stale_note_ids,
        question_ids=selected,
        question_note_ids=q_to_note,
        note_titles=titles,
    )


@router.post("/grammar-notes/refresher/complete")
def complete_grammar_refresher(
    body: RefresherCompleteIn, session: SessionDep
) -> dict[str, int]:
    """Record a fresh review date for grammar notes covered in a refresher quiz."""
    from tcf.path.models import LessonView

    refreshed = 0
    unique_ids = list(dict.fromkeys(body.note_ids))
    if unique_ids:
        active_ids = set(
            session.scalars(
                select(GrammarNote.id).where(
                    GrammarNote.id.in_(unique_ids),
                    GrammarNote.active.is_(True),
                )
            )
        )
        existing_today = set(
            session.scalars(
                select(LessonView.note_id).where(
                    LessonView.note_id.in_(list(active_ids)),
                    LessonView.day == body.day,
                )
            )
        )
        for nid in unique_ids:
            if nid in active_ids and nid not in existing_today:
                session.add(LessonView(note_id=nid, day=body.day))
                refreshed += 1
        session.commit()
    return {"refreshed": refreshed}


@router.put("/grammar-notes/{note_id}/bookmark")
def upsert_grammar_note_bookmark(
    note_id: str, body: GrammarNoteBookmarkIn, session: SessionDep
) -> dict[str, Any]:
    note = session.get(GrammarNote, note_id)
    if note is None or not note.active:
        raise HTTPException(404, "Grammar note not found")
    bm = session.get(GrammarNoteBookmark, note.id)
    if not body.pinned and not body.note:
        if bm is not None:
            session.delete(bm)
            session.commit()
        return {"status": "removed", "pinned": False, "note": ""}
    if bm is None:
        session.add(GrammarNoteBookmark(
            note_id=note.id, pinned=body.pinned, note=body.note, day=body.day
        ))
    else:
        bm.pinned = body.pinned
        bm.note = body.note
        bm.day = body.day
    session.commit()
    return {"status": "saved", "pinned": body.pinned, "note": body.note}


@router.delete("/grammar-notes/{note_id}/bookmark", status_code=204)
def delete_grammar_note_bookmark(note_id: str, session: SessionDep) -> Response:
    note = session.get(GrammarNote, note_id)
    if note is None:
        raise HTTPException(404, "Grammar note not found")
    bm = session.get(GrammarNoteBookmark, note_id)
    if bm is not None:
        session.delete(bm)
        session.commit()
    return Response(status_code=204)


@router.get("/grammar-notes/{note_id}", response_model=GrammarNoteOut)
def get_grammar_note(note_id: str, session: SessionDep, settings: SettingsDep) -> GrammarNoteOut:
    from tcf.path.models import LessonView
    from tcf.practice.models import Attempt

    note = session.get(GrammarNote, note_id)
    if note is None or not note.active:
        raise HTTPException(404, "Grammar note not found")
    quick_checks = session.scalars(
        select(Question.id).where(practice_filter(Question), Question.grammar_note_id == note.id,
                                  Question.format == "quick_check").order_by(Question.id)
    ).all()
    bm = session.get(GrammarNoteBookmark, note.id)
    last_day = max(
        session.scalars(select(LessonView.day).where(LessonView.note_id == note.id)),
        default=None,
    )

    related_qs = list(
        session.scalars(
            select(Question)
            .where(practice_filter(Question), Question.grammar_note_id == note.id)
            .order_by(Question.id)
        )
    )
    related_items: list[RelatedQuestionOut] = []
    if related_qs:
        qids = [q.id for q in related_qs]
        wrong_counts: dict[str, int] = defaultdict(int)
        for (qid,) in session.execute(
            select(Attempt.question_id).where(
                Attempt.question_id.in_(qids),
                Attempt.mode == "practice",
                Attempt.correct.is_(False),
            )
        ):
            wrong_counts[qid] += 1
        q_bookmarks = {
            b.question_id: b
            for b in session.scalars(
                select(QuestionBookmark).where(QuestionBookmark.question_id.in_(qids))
            )
        }
        for q in related_qs:
            wc = wrong_counts.get(q.id, 0)
            qbm = q_bookmarks.get(q.id)
            if wc > 0 or qbm is not None:
                related_items.append(RelatedQuestionOut(
                    question_id=q.id,
                    section=q.section,
                    level=q.level,
                    prompt=q.prompt,
                    wrong_count=wc,
                    bookmarked=qbm is not None,
                    bookmark_note=qbm.note if qbm is not None else "",
                ))
        related_items.sort(
            key=lambda r: (not r.bookmarked, -r.wrong_count, r.question_id)
        )
        related_items = related_items[:8]

    return GrammarNoteOut(
        id=note.id, level=note.level, title=note.title, body_md=note.body_md,
        category=note.category, pitfalls_vi=note.pitfalls_vi, quick_check_ids=list(quick_checks),
        examples=[ExampleOut(fr=ex["fr"], vi=ex["vi"],
                             audio_url=audio_url_for(ex.get("audio_key"), settings.audio_dir))
                  for ex in note.examples],
        pinned=bool(bm.pinned) if bm is not None else False,
        personal_note=bm.note if bm is not None else "",
        last_reviewed_day=last_day,
        related_questions=related_items,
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

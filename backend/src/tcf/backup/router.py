"""Export and restore all learner progress as one JSON document.

Restore validates the whole document first (shape, version and references to
content) and then replaces every progress table in a single transaction, so a
bad file never leaves the database half-restored.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from tcf.content.models import (
    Dictation,
    GrammarNote,
    GrammarNoteBookmark,
    Question,
    QuestionBookmark,
    QuestionFlag,
    VocabEntry,
)
from tcf.db import get_session
from tcf.dictation.models import DictationAttempt
from tcf.exam.models import ExamRelease, ExamSession
from tcf.exam.router import ExamResultOut
from tcf.path.models import CheckpointSession, ExternalListening, LessonView, UnitProgress
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import Mode
from tcf.profile.models import Profile
from tcf.profile.service import get_profile
from tcf.vocab.models import VocabCard, VocabReview

router = APIRouter(tags=["backup"])
SessionDep = Annotated[Session, Depends(get_session)]


class ProfileData(BaseModel):
    target_level: Literal["A2", "B1", "B2", "C1"]
    exam_date: date | None
    daily_minutes: int = Field(ge=15, le=240)
    ignore_punct: bool
    ignore_accents: bool
    placement_done: bool


class RatingData(BaseModel):
    section: str
    topic: str
    rating: float = Field(ge=100, le=699)


class AttemptData(BaseModel):
    question_id: str
    chosen: int = Field(ge=0, le=3)
    correct: bool
    mode: Mode
    day: date


class CardData(BaseModel):
    entry_id: str
    card: dict[str, Any]
    due: datetime


class ReviewData(BaseModel):
    entry_id: str
    rating: int = Field(ge=1, le=4)
    day: date


class PersonalWord(BaseModel):
    id: str
    fr: str
    vi: str
    level: str
    example_fr: str | None
    pos: str = "other"
    gender: str | None = None


class DictationAttemptData(BaseModel):
    dictation_id: str
    sentence_index: int
    typed: str
    accuracy: float = Field(ge=0, le=1)
    day: date
    checks: int = 1
    revealed: bool = False
    final: bool = True


class StudyDayData(BaseModel):
    day: date
    plan: list[dict[str, Any]]


class UnitProgressData(BaseModel):
    unit_id: str
    status: str
    started_day: date | None
    finished_day: date | None
    best_score: float | None


class LessonViewData(BaseModel):
    note_id: str
    day: date


class ExternalListeningData(BaseModel):
    day: date
    minutes: int = Field(ge=1, le=300)
    source: str


class ExamReleaseData(BaseModel):
    form: str
    released_day: date


class ExamSessionData(BaseModel):
    form: str
    day: date
    started_at: datetime
    finished_at: datetime | None
    sections: list[dict[str, Any]]
    result: ExamResultOut | None


class QuestionState(BaseModel):
    difficulty: float = Field(ge=100, le=699)
    flagged: bool


class FlagData(BaseModel):
    question_id: str
    reason: str
    day: date


class BookmarkData(BaseModel):
    question_id: str
    note: str = ""
    day: date


class GrammarNoteBookmarkData(BaseModel):
    note_id: str
    pinned: bool = True
    note: str = ""
    day: date


class Backup(BaseModel):
    version: Literal[1]
    exported_at: datetime
    profile: ProfileData
    skill_ratings: list[RatingData]
    attempts: list[AttemptData]
    question_state: dict[str, QuestionState] | None = None
    question_flags: list[FlagData] | None = None
    question_bookmarks: list[BookmarkData] = []
    grammar_note_bookmarks: list[GrammarNoteBookmarkData] = []
    vocab_cards: list[CardData]
    vocab_reviews: list[ReviewData]
    personal_vocab: list[PersonalWord]
    dictation_attempts: list[DictationAttemptData]
    study_days: list[StudyDayData]
    unit_progress: list[UnitProgressData] = []
    lesson_views: list[LessonViewData] = []
    external_listening: list[ExternalListeningData] = []
    exam_releases: list[ExamReleaseData] = []
    exam_sessions: list[ExamSessionData] = []


def export_backup(session: Session) -> Backup:
    p = get_profile(session)
    return Backup(
        version=1, exported_at=datetime.now(UTC),
        profile=ProfileData(target_level=p.target_level,
                            exam_date=p.exam_date, daily_minutes=p.daily_minutes,
                            ignore_punct=p.ignore_punct, ignore_accents=p.ignore_accents,
                            placement_done=p.placement_done),
        skill_ratings=[RatingData(section=r.section, topic=r.topic, rating=r.rating)
                       for r in session.scalars(select(SkillRating))],
        question_state={
            qid: QuestionState(difficulty=difficulty, flagged=flagged)
            for qid, difficulty, flagged in session.execute(
                select(Question.id, Question.difficulty, Question.flagged).order_by(Question.id))
        },
        question_flags=[FlagData(question_id=f.question_id, reason=f.reason, day=f.day)
                        for f in session.scalars(select(QuestionFlag).order_by(QuestionFlag.id))],
        question_bookmarks=[
            BookmarkData(question_id=b.question_id, note=b.note, day=b.day)
            for b in session.scalars(
                select(QuestionBookmark).order_by(QuestionBookmark.question_id)
            )
        ],
        grammar_note_bookmarks=[
            GrammarNoteBookmarkData(note_id=b.note_id, pinned=b.pinned, note=b.note, day=b.day)
            for b in session.scalars(
                select(GrammarNoteBookmark).order_by(GrammarNoteBookmark.note_id)
            )
        ],
        attempts=[AttemptData(question_id=a.question_id, chosen=a.chosen, correct=a.correct,
                              mode=a.mode, day=a.day)
                  for a in session.scalars(select(Attempt).order_by(Attempt.id))],
        vocab_cards=[CardData(entry_id=c.entry_id, card=c.card, due=c.due)
                     for c in session.scalars(select(VocabCard))],
        vocab_reviews=[ReviewData(entry_id=r.entry_id, rating=r.rating, day=r.day)
                       for r in session.scalars(select(VocabReview).order_by(VocabReview.id))],
        personal_vocab=[PersonalWord(id=e.id, fr=e.fr, vi=e.vi, level=e.level,
                                     example_fr=e.example_fr, pos=e.pos, gender=e.gender)
                        for e in session.scalars(select(VocabEntry)
                                                 .where(VocabEntry.source == "personal")
                                                 .order_by(VocabEntry.id))],
        dictation_attempts=[
            DictationAttemptData(dictation_id=d.dictation_id, sentence_index=d.sentence_index,
                                 typed=d.typed, accuracy=d.accuracy, day=d.day,
                                 checks=d.checks, revealed=d.revealed, final=d.final)
            for d in session.scalars(select(DictationAttempt).order_by(DictationAttempt.id))],
        study_days=[StudyDayData(day=s.day, plan=s.plan)
                    for s in session.scalars(select(StudyDay).order_by(StudyDay.day))],
        unit_progress=[UnitProgressData(unit_id=u.unit_id, status=u.status,
                                        started_day=u.started_day, finished_day=u.finished_day,
                                        best_score=u.best_score)
                       for u in session.scalars(select(UnitProgress)
                                                .order_by(UnitProgress.unit_id))],
        lesson_views=[LessonViewData(note_id=v.note_id, day=v.day)
                      for v in session.scalars(select(LessonView).order_by(LessonView.id))],
        external_listening=[ExternalListeningData(day=e.day, minutes=e.minutes, source=e.source)
                            for e in session.scalars(select(ExternalListening)
                                                     .order_by(ExternalListening.id))],
        exam_releases=[ExamReleaseData(form=r.form, released_day=r.released_day)
                       for r in session.scalars(select(ExamRelease).order_by(ExamRelease.form))],
        exam_sessions=[ExamSessionData(form=e.form, day=e.day, started_at=e.started_at,
                                       finished_at=e.finished_at, sections=e.sections,
                                       result=ExamResultOut.model_validate(e.result)
                                       if e.result else None)
                       for e in session.scalars(select(ExamSession)
                                                .where(ExamSession.finished_at.is_not(None))
                                                .order_by(ExamSession.id))],
    )


def _missing_references(session: Session, data: Backup) -> list[str]:
    questions = set(session.scalars(select(Question.id)))
    notes = set(session.scalars(select(GrammarNote.id)))
    dictations = set(session.scalars(select(Dictation.id)))
    entries = set(session.scalars(select(VocabEntry.id).where(VocabEntry.source == "content")))
    entries |= {w.id for w in data.personal_vocab}
    missing = {a.question_id for a in data.attempts} - questions
    # Ignore state-only entries from retired packs. Answers and reports still require IDs.
    missing |= {f.question_id for f in data.question_flags or []} - questions
    missing |= {b.question_id for b in data.question_bookmarks} - questions
    missing |= {b.note_id for b in data.grammar_note_bookmarks} - notes
    missing |= {d.dictation_id for d in data.dictation_attempts} - dictations
    missing |= ({c.entry_id for c in data.vocab_cards}
                | {r.entry_id for r in data.vocab_reviews}) - entries
    return sorted(missing)


@router.get("/backup")
def get_backup(session: SessionDep, day: date | None = None) -> JSONResponse:
    data = export_backup(session)
    session.commit()
    filename = f"tcf-backup-{(day or date.today()).isoformat()}.json"
    return JSONResponse(
        content=data.model_dump(mode="json"),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/backup")
def restore_backup(data: Backup, session: SessionDep) -> dict[str, str]:
    missing = _missing_references(session, data)
    if missing:
        raise HTTPException(422, f"Backup refers to unknown content: {', '.join(missing)}")
    try:
        for model in (VocabReview, VocabCard, DictationAttempt, Attempt, SkillRating, StudyDay,
                      UnitProgress, LessonView, ExternalListening, ExamSession, ExamRelease,
                      CheckpointSession):
            session.execute(delete(model))
        if data.question_state:
            for q in session.scalars(select(Question).where(Question.id.in_(data.question_state))):
                state = data.question_state[q.id]
                q.difficulty, q.flagged = state.difficulty, state.flagged
        if data.question_flags is not None:
            session.execute(delete(QuestionFlag))
            session.add_all(QuestionFlag(**f.model_dump()) for f in data.question_flags)
        session.execute(delete(QuestionBookmark))
        session.add_all(QuestionBookmark(**b.model_dump()) for b in data.question_bookmarks)
        session.execute(delete(GrammarNoteBookmark))
        session.add_all(
            GrammarNoteBookmark(**b.model_dump()) for b in data.grammar_note_bookmarks
        )
        session.execute(delete(VocabEntry).where(VocabEntry.source == "personal"))
        session.execute(delete(Profile))
        session.add(Profile(id=1, **data.profile.model_dump()))
        session.add_all(VocabEntry(id=w.id, fr=w.fr, vi=w.vi, pos=w.pos, gender=w.gender,
                                   level=w.level, theme="personnel", example_fr=w.example_fr,
                                   example_vi=None, source="personal", active=True)
                        for w in data.personal_vocab)
        session.flush()
        session.add_all(SkillRating(**r.model_dump()) for r in data.skill_ratings)
        session.add_all(Attempt(**a.model_dump()) for a in data.attempts)
        session.add_all(VocabCard(**c.model_dump()) for c in data.vocab_cards)
        session.add_all(VocabReview(**r.model_dump()) for r in data.vocab_reviews)
        session.add_all(DictationAttempt(**d.model_dump()) for d in data.dictation_attempts)
        session.add_all(StudyDay(**s.model_dump()) for s in data.study_days)
        session.add_all(UnitProgress(**u.model_dump()) for u in data.unit_progress)
        session.add_all(LessonView(**v.model_dump()) for v in data.lesson_views)
        session.add_all(ExternalListening(**e.model_dump()) for e in data.external_listening)
        session.add_all(ExamRelease(**r.model_dump()) for r in data.exam_releases)
        # Historical attempts are unassigned. Restored results use the new session IDs.
        exams = [ExamSession(**e.model_dump(), attempt_floor=0) for e in data.exam_sessions
                 if e.finished_at is not None]
        session.add_all(exams)
        session.flush()
        for exam in exams:
            if exam.result is not None:
                exam.result = {**exam.result, "session_id": exam.id}
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {"status": "restored"}

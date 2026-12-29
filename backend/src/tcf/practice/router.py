"""Answer questions and read progress statistics."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from tcf.config import Settings, get_settings
from tcf.content.models import GrammarNote, Question, QuestionBookmark, VocabEntry
from tcf.content.pool import practice_filter
from tcf.db import get_session
from tcf.dictation.models import DictationAttempt
from tcf.exam.models import ExamSession
from tcf.exam.router import SectionResult
from tcf.path.models import ExternalListening
from tcf.practice.conjugation import all_verb_tables, generate_drills
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import SECTIONS, Mode, record_attempt, summary
from tcf.profile.service import get_profile
from tcf.rating import START_RATING, level_for, level_threshold, update
from tcf.sources.lexicon import load_optional_lexicon
from tcf.vocab.models import VocabCard, VocabReview
from tcf.vocab.router import KNOWN_STABILITY_DAYS

router = APIRouter(tags=["practice"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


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
    session_id: int | None = None
    day: date
    form: str
    sections: list[SectionResult]


class SectionProgress(BaseModel):
    section: str
    rating: float
    level: str
    correct_28d: int
    total_28d: int


class DictationProgress(BaseModel):
    sentences_28d: int
    avg_accuracy_28d: float | None


class VocabProgress(BaseModel):
    total: int
    learned: int
    known: int
    reviews_28d: int


class MistakeOut(BaseModel):
    question_id: str
    section: str
    level: str
    topic: str
    format: str | None = None
    prompt: str
    wrong_count: int
    last_day: date
    grammar_note_id: str | None = None
    grammar_note_title: str | None = None


class ConjugationDrillOut(BaseModel):
    verb: str
    meaning_vi: str
    level: str
    tense: str
    tense_label: str
    pronoun: str
    answer: str
    accepted: list[str]
    ipa: str | None = None
    hint_vi: str


class EloPoint(BaseModel):
    day: date
    section: str
    rating: float


class ExamReadiness(BaseModel):
    status: Literal["ready", "on_track", "needs_work", "no_data"]
    weakest_section: str | None = None
    min_rating: float
    target_score: int
    gap: int
    days_left: int | None = None
    velocity_per_week: float | None = None
    estimated_weeks: float | None = None
    summary_vi: str


class Progress(BaseModel):
    target_level: str
    target_score: int
    weeks: list[Week]
    topics: list[Topic]
    exams: list[Sitting]
    sections: list[SectionProgress] = []
    dictation: DictationProgress | None = None
    vocab: VocabProgress | None = None
    external_listening_minutes_28d: int = 0
    elo_history: list[EloPoint] = []
    readiness: ExamReadiness | None = None


_SECTION_VI = {"listening": "Nghe", "structures": "Ngữ pháp", "reading": "Đọc"}


def build_elo_history(
    attempts: Sequence[tuple[date, str, float, bool]],
    current_ratings: dict[str, float],
    start_day: date,
    end_day: date,
) -> list[EloPoint]:
    """Replay practice attempts per section and anchor the curve to current SkillRating."""
    running: dict[str, float] = {s: START_RATING for s in SECTIONS}
    daily_raw: dict[tuple[date, str], float] = {}
    for d, section, difficulty, right in attempts:
        if section not in running or d > end_day:
            continue
        new_rating, _ = update(running[section], difficulty, right)
        running[section] = new_rating
        daily_raw[(d, section)] = new_rating
    offsets = {s: current_ratings.get(s, START_RATING) - running[s] for s in SECTIONS}
    points = [
        EloPoint(
            day=d,
            section=section,
            rating=round(max(100.0, min(699.0, rating + offsets[section])), 1),
        )
        for (d, section), rating in sorted(daily_raw.items())
        if start_day <= d <= end_day
    ]
    return points


def compute_readiness(
    sections: Sequence[SectionProgress],
    elo_history: Sequence[EloPoint],
    target_score: int,
    days_left: int | None,
) -> ExamReadiness:
    """Estimate exam readiness from weakest skill, target gap, and Elo trend velocity."""
    has_activity = any(s.total_28d > 0 or s.rating != START_RATING for s in sections)
    if not sections or not has_activity:
        return ExamReadiness(
            status="no_data",
            weakest_section=None,
            min_rating=START_RATING,
            target_score=target_score,
            gap=max(0, round(target_score - START_RATING)),
            days_left=days_left,
            velocity_per_week=None,
            estimated_weeks=None,
            summary_vi="Hãy luyện thêm vài buổi để app dự báo mức độ sẵn sàng thi.",
        )
    weakest = min(sections, key=lambda s: s.rating)
    gap = max(0, round(target_score - weakest.rating))
    pts = [p for p in elo_history if p.section == weakest.section]
    velocity: float | None = None
    estimated_weeks: float | None = None
    if len(pts) >= 2:
        span_days = (pts[-1].day - pts[0].day).days
        if span_days >= 7:
            velocity = round((pts[-1].rating - pts[0].rating) / (span_days / 7.0), 1)
            if gap > 0 and velocity >= 3.0:
                estimated_weeks = round(gap / velocity, 1)

    weak_name = _SECTION_VI.get(weakest.section, weakest.section)
    if gap == 0:
        status: Literal["ready", "on_track", "needs_work", "no_data"] = "ready"
        summary_vi = f"Cả ba kỹ năng đều đã đạt mốc mục tiêu {target_score} điểm."
    elif (
        days_left is not None
        and estimated_weeks is not None
        and estimated_weeks <= days_left / 7.0
    ):
        status = "on_track"
        summary_vi = (
            f"Phần cần đẩy mạnh nhất là {weak_name} (còn {gap} điểm). "
            f"Theo đà +{velocity} điểm/tuần, dự kiến đạt sau khoảng {estimated_weeks} tuần."
        )
    elif estimated_weeks is not None and days_left is None:
        status = "on_track"
        summary_vi = (
            f"Phần yếu nhất là {weak_name} (còn {gap} điểm). "
            f"Với tốc độ +{velocity} điểm/tuần, dự kiến đạt sau khoảng {estimated_weeks} tuần."
        )
    else:
        status = "needs_work"
        summary_vi = (
            f"Cần ưu tiên kỹ năng {weak_name} (còn {gap} điểm so với mục tiêu {target_score})."
        )
    return ExamReadiness(
        status=status,
        weakest_section=weakest.section,
        min_rating=weakest.rating,
        target_score=target_score,
        gap=gap,
        days_left=days_left,
        velocity_per_week=velocity,
        estimated_weeks=estimated_weeks,
        summary_vi=summary_vi,
    )


@router.get("/practice/mistakes", response_model=list[MistakeOut])
def list_mistakes(
    session: SessionDep,
    section: Literal["listening", "structures", "reading"] | None = None,
    include_fixed: bool = False,
    limit: Annotated[int, Query(ge=1, le=1000)] = 30,
) -> list[MistakeOut]:
    stmt = (
        select(
            Attempt.question_id,
            Attempt.correct,
            Attempt.day,
            Question.section,
            Question.level,
            Question.topic,
            Question.format,
            Question.prompt,
            Question.grammar_note_id,
            GrammarNote.title,
        )
        .join(Question, Question.id == Attempt.question_id)
        .outerjoin(GrammarNote, GrammarNote.id == Question.grammar_note_id)
        .where(Attempt.mode == "practice", practice_filter(Question))
        .order_by(Attempt.day, Attempt.id)
    )
    if section is not None:
        stmt = stmt.where(Question.section == section)

    stats: dict[str, dict[str, Any]] = {}
    for qid, right, d, sec, level, topic, fmt, prompt, note_id, note_title in session.execute(stmt):
        rec = stats.setdefault(qid, {
            "question_id": qid,
            "section": sec,
            "level": level,
            "topic": topic,
            "format": fmt,
            "prompt": prompt,
            "wrong_count": 0,
            "last_day": d,
            "last_correct": bool(right),
            "grammar_note_id": note_id,
            "grammar_note_title": note_title,
        })
        rec["last_day"] = d
        rec["last_correct"] = bool(right)
        if not right:
            rec["wrong_count"] += 1

    filtered = [
        rec for rec in stats.values()
        if rec["wrong_count"] > 0 and (include_fixed or not rec["last_correct"])
    ]
    filtered.sort(key=lambda r: (r["last_day"], r["wrong_count"]), reverse=True)
    return [
        MistakeOut(**{k: v for k, v in rec.items() if k != "last_correct"})
        for rec in filtered[:limit]
    ]


class ReviewCountsOut(BaseModel):
    vocab: int
    mistakes: int
    bookmarks: int


@router.get("/review-counts", response_model=ReviewCountsOut)
def review_counts(session: SessionDep) -> ReviewCountsOut:
    """Sizes of the due-card, mistake and bookmark lists, for the menu badges."""
    latest = (
        select(Attempt.correct)
        .join(Question, Question.id == Attempt.question_id)
        .where(Attempt.mode == "practice", practice_filter(Question))
        .ext(distinct_on(Attempt.question_id))
        .order_by(Attempt.question_id, Attempt.day.desc(), Attempt.id.desc())
        .subquery()
    )
    vocab = session.scalar(
        select(func.count()).select_from(VocabCard).join(VocabEntry)
        .where(VocabCard.due <= datetime.now(UTC), VocabEntry.active.is_(True)))
    mistakes = session.scalar(
        select(func.count()).select_from(latest).where(latest.c.correct.is_(False)))
    bookmarks = session.scalar(
        select(func.count()).select_from(QuestionBookmark)
        .join(Question, Question.id == QuestionBookmark.question_id)
        .where(practice_filter(Question)))
    return ReviewCountsOut(vocab=vocab or 0, mistakes=mistakes or 0, bookmarks=bookmarks or 0)


class VerbFormOut(BaseModel):
    pronoun: str
    form: str


class VerbTableOut(BaseModel):
    infinitive: str
    meaning_vi: str
    level: str
    aux: str
    pp: str
    reflexive: bool
    tenses: dict[str, list[VerbFormOut]]


@router.get("/practice/conjugation/reference", response_model=list[VerbTableOut])
def conjugation_reference() -> list[VerbTableOut]:
    return [
        VerbTableOut(
            infinitive=t.infinitive,
            meaning_vi=t.meaning_vi,
            level=t.level,
            aux=t.aux,
            pp=t.pp,
            reflexive=t.reflexive,
            tenses={
                tense: [VerbFormOut(pronoun=f.pronoun, form=f.form) for f in forms]
                for tense, forms in t.tenses.items()
            },
        )
        for t in all_verb_tables()
    ]


@router.get("/practice/conjugation", response_model=list[ConjugationDrillOut])
def conjugation_drills(
    settings: SettingsDep,
    level: Literal["A2", "B1", "B2"] | None = None,
    tense: Literal[
        "present", "imparfait", "passe_compose", "plus_que_parfait",
        "futur", "conditionnel", "subjonctif", "imperatif",
    ] | None = None,
    verb: str | None = None,
    count: Annotated[int, Query(ge=1, le=30)] = 10,
) -> list[ConjugationDrillOut]:
    lex = load_optional_lexicon(settings.lexicon_path)
    return [
        ConjugationDrillOut(**asdict(item))
        for item in generate_drills(level=level, tense=tense, verb=verb, count=count, lexicon=lex)
    ]


@router.get("/stats/progress")
def progress(day: date, session: SessionDep) -> Progress:
    start = day - timedelta(days=27)
    weeks = [Week(start=start + timedelta(days=i), end=start + timedelta(days=i + 6))
             for i in range(0, 28, 7)]
    totals: Counter[tuple[str, str]] = Counter()
    errors: Counter[tuple[str, str]] = Counter()
    sec_totals: Counter[str] = Counter()
    sec_correct: Counter[str] = Counter()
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
        sec_totals[section] += 1
        sec_correct[section] += int(right)
        totals[section, topic] += 1
        if not right:
            errors[section, topic] += 1

    weakest = sorted(errors, key=lambda k: (-errors[k], -errors[k] / totals[k], k))[:5]
    topics = [Topic(section=k[0], topic=k[1], correct=totals[k] - errors[k], total=totals[k])
              for k in weakest]
    exams = [
        Sitting(session_id=e.id, day=e.day, form=e.form, sections=e.result["sections"])
        for e in session.scalars(select(ExamSession).where(
            ExamSession.finished_at.is_not(None), ExamSession.day <= day,
        ).order_by(ExamSession.day.desc(), ExamSession.id.desc()))
        if e.result and e.result.get("sections")
    ]
    sections: list[SectionProgress] = []
    for sec in SECTIONS:
        stored = session.get(SkillRating, (sec, ""))
        rating = stored.rating if stored else START_RATING
        sections.append(SectionProgress(
            section=sec, rating=round(rating, 1), level=level_for(rating),
            correct_28d=sec_correct[sec], total_28d=sec_totals[sec],
        ))
    dict_row = session.execute(
        select(func.count(DictationAttempt.id), func.avg(DictationAttempt.accuracy))
        .where(DictationAttempt.final.is_(True), DictationAttempt.day.between(start, day))
    ).one()
    dict_count = int(dict_row[0] or 0)
    dict_avg = round(float(dict_row[1]), 4) if dict_count and dict_row[1] is not None else None
    dictation_progress = DictationProgress(sentences_28d=dict_count, avg_accuracy_28d=dict_avg)

    active_ids = set(session.scalars(select(VocabEntry.id).where(VocabEntry.active.is_(True))))
    cards = {c.entry_id: c.card for c in session.scalars(select(VocabCard))
             if c.entry_id in active_ids}
    known_count = sum((c.get("stability") or 0) >= KNOWN_STABILITY_DAYS for c in cards.values())
    reviews_28d = int(session.scalar(
        select(func.count(VocabReview.id)).where(VocabReview.day.between(start, day))
    ) or 0)
    vocab_progress = VocabProgress(
        total=len(active_ids), learned=len(cards), known=known_count, reviews_28d=reviews_28d,
    )
    external_28d = int(session.scalar(
        select(func.coalesce(func.sum(ExternalListening.minutes), 0))
        .where(ExternalListening.day.between(start, day))
    ) or 0)

    profile = get_profile(session)
    target = profile.target_level
    target_score = level_threshold(target)
    days_left = max(0, (profile.exam_date - day).days) if profile.exam_date else None
    history_rows = list(session.execute(
        select(Attempt.day, Question.section, Question.difficulty, Attempt.correct)
        .join(Question, Question.id == Attempt.question_id)
        .where(Attempt.mode == "practice", Attempt.day <= day)
        .order_by(Attempt.day, Attempt.id)
    ).all())
    current_ratings = {s.section: s.rating for s in sections}
    elo_history = build_elo_history(
        [(r[0], r[1], float(r[2]), bool(r[3])) for r in history_rows],
        current_ratings,
        day - timedelta(days=55),
        day,
    )
    readiness = compute_readiness(sections, elo_history, target_score, days_left)

    return Progress(
        target_level=target, target_score=target_score,
        weeks=weeks, topics=topics, exams=exams, sections=sections,
        dictation=dictation_progress, vocab=vocab_progress,
        external_listening_minutes_28d=external_28d,
        elo_history=elo_history, readiness=readiness,
    )

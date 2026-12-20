"""Recording answers and keeping the learner's ratings up to date."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.router import get_active_question
from tcf.exam.models import ExamSession
from tcf.path.models import CheckpointSession
from tcf.practice.models import Attempt, SkillRating
from tcf.profile.models import Profile
from tcf.rating import START_RATING, level_for, update

Mode = Literal["practice", "placement", "checkpoint", "exam"]
SECTIONS = ("listening", "structures", "reading")
K_FACTORS: dict[str, tuple[float, float]] = {
    "practice": (24, 8), "placement": (60, 0), "checkpoint": (24, 8), "exam": (0, 0),
}


@dataclass
class AttemptResult:
    correct: bool
    answer: int
    explanation_vi: str
    transcript: list[dict[str, Any]] | None
    evidence: str | None
    grammar_note_id: str | None
    section_rating: float


def get_rating(session: Session, section: str, topic: str = "") -> SkillRating:
    rating = session.get(SkillRating, (section, topic))
    if rating is None:
        rating = SkillRating(section=section, topic=topic, rating=START_RATING)
        session.add(rating)
    return rating


def record_attempt(
    session: Session, question_id: str, chosen: int, mode: Mode, day: date,
    session_id: int | None = None,
) -> AttemptResult:
    if mode in ("exam", "checkpoint"):
        if session_id is None:
            raise HTTPException(422, "Thiếu mã lượt làm bài.")
        if mode == "exam":
            exam = session.get(ExamSession, session_id, with_for_update=True)
            if not exam or exam.finished_at is not None:
                raise HTTPException(409, "Lượt thi không còn mở.")
            ids = [qid for part in exam.sections for qid in part["question_ids"]]
        else:
            test = session.get(CheckpointSession, session_id, with_for_update=True)
            if not test or test.finished:
                raise HTTPException(409, "Lượt kiểm tra không còn mở.")
            ids = test.question_ids
        if question_id not in ids:
            raise HTTPException(422, "Câu hỏi không thuộc lượt làm bài này.")
        if session.scalar(select(Attempt.id).where(
            Attempt.mode == mode, Attempt.session_id == session_id,
            Attempt.question_id == question_id,
        )) is not None:
            raise HTTPException(409, "Câu này đã được trả lời.")
    elif session_id is not None:
        raise HTTPException(422, "Chế độ này không dùng mã lượt làm bài.")
    if mode != "exam":
        # Overlapping tabs share the same learner ratings, including newly seen topics.
        session.get(Profile, 1, with_for_update=True)
    question = get_active_question(session, question_id)
    correct = chosen == question.answer
    if mode == "exam":
        stored = session.get(SkillRating, (question.section, ""))
        rating = stored.rating if stored else START_RATING
    else:
        k_user, k_item = K_FACTORS[mode]
        section = get_rating(session, question.section)
        topic = get_rating(session, question.section, question.topic)
        rating, difficulty = update(section.rating, question.difficulty, correct, k_user, k_item)
        topic.rating, _ = update(topic.rating, question.difficulty, correct, k_user, k_item)
        section.rating, question.difficulty = rating, difficulty

    session.add(Attempt(question_id=question.id, chosen=chosen, correct=correct,
                        mode=mode, day=day, session_id=session_id))
    session.commit()
    return AttemptResult(
        correct=correct, answer=question.answer, explanation_vi=question.explanation_vi,
        transcript=question.script if question.section == "listening" else None,
        evidence=question.evidence,
        grammar_note_id=question.grammar_note_id, section_rating=round(rating, 1),
    )


def summary(session: Session, day: date) -> dict[str, dict[str, Any]]:
    """Per-section rating, level and accuracy over the 14 days ending on ``day``."""
    from tcf.content.models import Question

    start = day - timedelta(days=13)
    rows = session.execute(
        select(Question.section, Attempt.correct)
        .join(Question, Question.id == Attempt.question_id)
        .where(Attempt.day >= start, Attempt.day <= day)
    ).all()
    out: dict[str, dict[str, Any]] = {}
    for section in SECTIONS:
        results = [correct for sec, correct in rows if sec == section]
        stored = session.get(SkillRating, (section, ""))
        rating = stored.rating if stored else START_RATING
        out[section] = {
            "rating": round(rating, 1),
            "level": level_for(rating),
            "attempts_14d": len(results),
            "accuracy_14d": round(sum(results) / len(results), 4) if results else None,
        }
    return out

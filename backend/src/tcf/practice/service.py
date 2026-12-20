"""Recording answers and keeping the learner's ratings up to date."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.router import get_active_question
from tcf.practice.models import Attempt, SkillRating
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
    session: Session, question_id: str, chosen: int, mode: Mode, day: date
) -> AttemptResult:
    question = get_active_question(session, question_id)
    correct = chosen == question.answer
    k_user, k_item = K_FACTORS[mode]

    section = get_rating(session, question.section)
    topic = get_rating(session, question.section, question.topic)
    section.rating, new_difficulty = update(section.rating, question.difficulty, correct,
                                            k_user, k_item)
    topic.rating, _ = update(topic.rating, question.difficulty, correct, k_user, k_item)
    question.difficulty = new_difficulty

    session.add(Attempt(question_id=question.id, chosen=chosen, correct=correct,
                        mode=mode, day=day))
    session.commit()
    return AttemptResult(
        correct=correct, answer=question.answer, explanation_vi=question.explanation_vi,
        transcript=question.script if question.section == "listening" else None,
        evidence=question.evidence,
        grammar_note_id=question.grammar_note_id, section_rating=round(section.rating, 1),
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

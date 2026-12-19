"""Mock exams on held-out forms, a Rasch estimate of the TCF score, and item statistics.

An exam form is a set of ``split: exam`` questions sharing an ``exam_form``
letter. Taking it once releases it to practice. Answers in exam mode never
change ratings or item difficulties.
"""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.models import Question
from tcf.exam.models import ExamRelease, ExamSession
from tcf.practice.models import Attempt
from tcf.rating import MAX_RATING, MIN_RATING, SCALE, level_for

SECTION_MINUTES = {"listening": 25, "structures": 15, "reading": 45}
_A = math.log(10) / SCALE  # rating.expected() as a logistic curve: 1 / (1 + e^(-a(θ - b)))
FLAG_MIN_ATTEMPTS = 5


def _p(theta: float, b: float) -> float:
    return 1 / (1 + math.exp(-_A * (theta - b)))


def rasch_estimate(difficulties: list[float], correct: list[bool]) -> tuple[float, float]:
    """Maximum-likelihood ability on the TCF scale and its standard error.

    All right or all wrong has no finite estimate: the result is clamped to the
    scale's ends, with the standard error at that point."""
    if not difficulties or len(difficulties) != len(correct):
        raise ValueError("need one result per difficulty")
    right = sum(correct)
    if right == len(correct):
        theta = MAX_RATING
    elif right == 0:
        theta = MIN_RATING
    else:
        theta = sum(difficulties) / len(difficulties)
        for _ in range(100):
            ps = [_p(theta, b) for b in difficulties]
            gradient = sum(int(x) - p for x, p in zip(correct, ps, strict=True))
            information = _A * sum(p * (1 - p) for p in ps)
            step = gradient / information
            theta = max(MIN_RATING, min(MAX_RATING, theta + step))
            if abs(step) < 0.01:
                break
    information = _A ** 2 * sum(_p(theta, b) * (1 - _p(theta, b)) for b in difficulties)
    return theta, 1 / math.sqrt(information)


def _form_questions(session: Session, form: str) -> list[Question]:
    return list(session.scalars(
        select(Question).where(Question.active.is_(True), Question.flagged.is_(False),
                               Question.split == "exam", Question.exam_form == form)
    ))


def list_forms(session: Session) -> list[dict[str, Any]]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for form, section in session.execute(
        select(Question.exam_form, Question.section).where(
            Question.active.is_(True), Question.flagged.is_(False), Question.split == "exam")
    ):
        if form:
            counts[form][section] += 1
    taken = set(session.scalars(select(ExamSession.form)
                                .where(ExamSession.finished_at.is_not(None))))
    released = set(session.scalars(select(ExamRelease.form)))
    return [{"form": form, "counts": {s: counts[form][s] for s in SECTION_MINUTES},
             "taken": form in taken, "released": form in released}
            for form in sorted(counts)]


def start_exam(session: Session, form: str, day: date) -> tuple[ExamSession, list[dict[str, Any]]]:
    questions = _form_questions(session, form)
    if not questions:
        raise LookupError(form)
    floor = session.scalar(select(func.max(Attempt.id))) or 0
    sections = [
        {"section": section, "minutes": minutes,
         "question_ids": [q.id for q in sorted(questions, key=lambda q: (q.difficulty, q.id))
                          if q.section == section]}
        for section, minutes in SECTION_MINUTES.items()
    ]
    exam = ExamSession(form=form, day=day, started_at=datetime.now(UTC), attempt_floor=floor,
                       sections=sections)
    session.add(exam)
    session.commit()
    return exam, sections


def finish_exam(session: Session, exam: ExamSession, day: date) -> dict[str, Any]:
    """Score each section from the exam-mode answers given since the session started
    (latest answer per question; unanswered counts as wrong), then release the form."""
    ids = [qid for s in exam.sections for qid in s["question_ids"]]
    latest: dict[str, bool] = {}
    for qid, correct in session.execute(
        select(Attempt.question_id, Attempt.correct)
        .where(Attempt.mode == "exam", Attempt.id > exam.attempt_floor,
               Attempt.question_id.in_(ids))
        .order_by(Attempt.id)
    ):
        latest[qid] = correct
    difficulty = dict(session.execute(
        select(Question.id, Question.difficulty).where(Question.id.in_(ids))).all())

    results = []
    for s in exam.sections:
        qids = s["question_ids"]
        if not qids:
            continue
        answers = [latest.get(q, False) for q in qids]
        theta, se = rasch_estimate([difficulty[q] for q in qids], answers)
        results.append({"section": s["section"], "total": len(qids),
                        "answered": sum(q in latest for q in qids), "correct": sum(answers),
                        "score": round(theta), "se": round(se), "level": level_for(theta)})
    result = {"session_id": exam.id, "form": exam.form, "sections": results}
    exam.finished_at = datetime.now(UTC)
    exam.result = result
    if session.get(ExamRelease, exam.form) is None:
        session.add(ExamRelease(form=exam.form, released_day=day))
    session.commit()
    return result


@dataclass
class ItemStat:
    question_id: str
    attempts: int
    p_correct: float
    top_distractor: int | None
    top_distractor_share: float
    flag: str | None


def item_report(session: Session) -> list[ItemStat]:
    """Per-question answer statistics, flagged questions first."""
    keys = dict(session.execute(select(Question.id, Question.answer)).all())
    chosen: dict[str, Counter[int]] = defaultdict(Counter)
    for qid, choice in session.execute(select(Attempt.question_id, Attempt.chosen)):
        chosen[qid][choice] += 1
    stats = []
    for qid, counts in chosen.items():
        n = sum(counts.values())
        right = counts[keys[qid]]
        wrong = [(c, k) for k, c in counts.items() if k != keys[qid]]
        top_count, top = max(wrong) if wrong else (0, None)
        flag = None
        if top_count > right:
            flag = "distractor chosen more than the key"
        elif n >= FLAG_MIN_ATTEMPTS and right == n:
            flag = "always right after 5+ attempts"
        elif n >= FLAG_MIN_ATTEMPTS and right == 0:
            flag = "never right after 5+ attempts"
        stats.append(ItemStat(qid, n, round(right / n, 4), top, round(top_count / n, 4), flag))
    return sorted(stats, key=lambda s: (s.flag is None, s.p_correct, s.question_id))

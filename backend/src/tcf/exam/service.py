"""Mock exams on held-out forms, a Rasch estimate of the TCF score, and item statistics.

An exam form is a set of ``split: exam`` questions sharing an ``exam_form``
letter. Taking it once releases it to practice. Answers in exam mode never
change ratings or item difficulties.

Two more forms, MIX and MINI, are drawn at random from the practice questions.
"""

import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from tcf.audio.urls import audio_url_for
from tcf.content.models import Question
from tcf.content.pool import practice_filter
from tcf.content.router import passage_out
from tcf.exam.models import ExamRelease, ExamSession
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt
from tcf.rating import MAX_RATING, MIN_RATING, SCALE, level_for

SECTION_MINUTES = {"listening": 25, "structures": 15, "reading": 45}
_A = math.log(10) / SCALE  # rating.expected() as a logistic curve: 1 / (1 + e^(-a(θ - b)))
# Number of questions per level. MIX has the layout of the written forms and MINI is a short
# version; both are drawn from the practice questions, so they never run out.
BLUEPRINTS: dict[str, dict[str, dict[str, int]]] = {
    "MIX": {"listening": {"A1": 4, "A2": 7, "B1": 8, "B2": 6, "C1": 4},
            "structures": {"A1": 2, "A2": 4, "B1": 5, "B2": 4, "C1": 3},
            "reading": {"A1": 4, "A2": 6, "B1": 8, "B2": 7, "C1": 4}},
    "MINI": {"listening": {"A1": 1, "A2": 3, "B1": 3, "B2": 2, "C1": 1},
             "structures": {"A1": 1, "A2": 1, "B1": 2, "B2": 1, "C1": 1},
             "reading": {"A1": 2, "A2": 2, "B1": 2, "B2": 2, "C1": 2}},
}
MINI_MINUTES = {"listening": 9, "structures": 5, "reading": 16}
REUSE_DAYS = 30  # a question answered more recently is drawn only when nothing else is left
MONTHLY, WEEKLY = 28, 7  # days between two suggested exams
SPRINT_DAYS = 28  # before the exam date
FIRST_AFTER = 14  # days of study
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
    forms = [{"form": form, "counts": {s: counts[form][s] for s in SECTION_MINUTES},
              "taken": form in taken, "released": form in released}
             for form in sorted(counts)]
    pool = {(s, lv): n for s, lv, n in session.execute(
        select(Question.section, Question.level, func.count())
        .where(practice_filter(Question)).group_by(Question.section, Question.level))}
    for form, blueprint in BLUEPRINTS.items():
        if all(pool.get((s, lv), 0) >= n
               for s, levels in blueprint.items() for lv, n in levels.items()):
            forms.append({"form": form,
                          "counts": {s: sum(levels.values()) for s, levels in blueprint.items()},
                          "taken": form in taken, "released": True})
    return forms


def _draw(session: Session, form: str, day: date) -> list[Question]:
    """Random practice questions following the form's blueprint, avoiding recent ones and
    those planned for today."""
    last = dict(session.execute(
        select(Attempt.question_id, func.max(Attempt.day)).group_by(Attempt.question_id)).all())
    today = session.get(StudyDay, day)
    for item_id in (i for t in today.plan for i in t["item_ids"]) if today else ():
        last[item_id] = day
    groups: dict[tuple[str, str], dict[str, list[Question]]] = defaultdict(
        lambda: defaultdict(list))
    for q in session.scalars(select(Question).where(practice_filter(Question))
                             .order_by(Question.id)):
        groups[q.section, q.level][q.passage_id or q.id].append(q)

    def rank(group: list[Question]) -> tuple[date, float]:
        seen = max((last[q.id] for q in group if q.id in last), default=date.min)
        recent = seen != date.min and (day - seen).days < REUSE_DAYS
        return seen if recent else date.min, random.random()

    drawn: list[Question] = []
    for section, levels in BLUEPRINTS[form].items():
        for level, needed in levels.items():
            ranked = sorted(groups[section, level].values(), key=rank)
            questions = [q for group in ranked for q in group]
            if len(questions) < needed:
                raise LookupError(form)
            drawn += questions[:needed]
    return drawn


def suggest_exam(session: Session, day: date, days_left: int | None) -> str | None:
    """The form to take now: weekly in the last four weeks before the exam, monthly earlier,
    the first one after two weeks of study. Written forms not taken yet come first."""
    if days_left is not None and days_left < 2:
        return None
    sprint = days_left is not None and days_left <= SPRINT_DAYS
    last = session.scalar(select(func.max(ExamSession.day)).where(
        ExamSession.finished_at.is_not(None), ExamSession.form != "MINI"))
    if last is not None:
        if (day - last).days < (WEEKLY if sprint else MONTHLY):
            return None
    elif not sprint:
        studied = session.scalar(
            select(func.count()).select_from(StudyDay).where(StudyDay.day < day))
        if (studied or 0) < FIRST_AFTER:
            return None
    forms = list_forms(session)
    fresh = [str(f["form"]) for f in forms if f["form"] not in BLUEPRINTS and not f["taken"]]
    if fresh:
        return fresh[0]
    return "MIX" if any(f["form"] == "MIX" for f in forms) else None


def start_exam(session: Session, form: str, day: date) -> tuple[ExamSession, list[dict[str, Any]]]:
    if form in BLUEPRINTS:  # in order of level, with the questions on a text together
        questions = _draw(session, form, day)
    else:
        questions = sorted(_form_questions(session, form), key=lambda q: (q.difficulty, q.id))
    if not questions:
        raise LookupError(form)
    minutes_for = MINI_MINUTES if form == "MINI" else SECTION_MINUTES
    sections = [
        {"section": section, "minutes": minutes,
         "question_ids": [q.id for q in questions if q.section == section]}
        for section, minutes in minutes_for.items()
    ]
    exam = ExamSession(form=form, day=day, started_at=datetime.now(UTC), attempt_floor=0,
                       sections=sections)
    session.add(exam)
    session.commit()
    return exam, sections


def active_exam(session: Session) -> dict[str, Any] | None:
    """Return the latest unfinished mock exam sitting with its answered question ids."""
    exam = session.scalars(
        select(ExamSession)
        .where(ExamSession.finished_at.is_(None))
        .order_by(ExamSession.id.desc())
    ).first()
    if exam is None:
        return None
    answered_ids = list(session.scalars(
        select(Attempt.question_id)
        .where(Attempt.mode == "exam", Attempt.session_id == exam.id)
        .order_by(Attempt.id)
    ))
    return {
        "session_id": exam.id,
        "form": exam.form,
        "day": exam.day,
        "started_at": exam.started_at,
        "sections": exam.sections,
        "answered_ids": answered_ids,
    }


def abandon_exam(session: Session, exam: ExamSession) -> None:
    """Delete an unfinished sitting and its exam-mode answers without releasing the form."""
    session.query(Attempt).filter(
        Attempt.mode == "exam", Attempt.session_id == exam.id
    ).delete()
    session.delete(exam)
    session.commit()


def exam_review(session: Session, exam: ExamSession, audio_dir: Path) -> list[dict[str, Any]]:
    """Return every answered question in a finished sitting with its key and explanation."""
    ids = [qid for s in exam.sections for qid in s["question_ids"]]
    if not ids:
        return []
    latest: dict[str, tuple[int, bool]] = {}
    for qid, chosen, correct in session.execute(
        select(Attempt.question_id, Attempt.chosen, Attempt.correct)
        .where(Attempt.mode == "exam", Attempt.session_id == exam.id,
               Attempt.question_id.in_(ids))
        .order_by(Attempt.id)
    ):
        latest[qid] = (int(chosen), bool(correct))
    if not latest:
        return []
    questions = {
        q.id: q
        for q in session.scalars(select(Question).where(Question.id.in_(list(latest))))
    }
    items: list[dict[str, Any]] = []
    for qid in ids:
        if qid not in latest or qid not in questions:
            continue
        chosen, correct = latest[qid]
        q = questions[qid]
        items.append({
            "question": {
                "id": q.id,
                "section": q.section,
                "level": q.level,
                "topic": q.topic,
                "prompt": q.prompt,
                "options": q.options,
                "format": q.format,
                "audio_url": audio_url_for(q.audio_key, audio_dir),
                "passage": passage_out(q.passage).model_dump() if q.passage else None,
            },
            "chosen": chosen,
            "result": {
                "correct": correct,
                "answer": q.answer,
                "explanation_vi": q.explanation_vi,
                "transcript": q.script,
                "evidence": q.evidence,
                "grammar_note_id": q.grammar_note_id,
                "section_rating": 0.0,
            },
        })
    return items


def finish_exam(session: Session, exam: ExamSession, day: date) -> dict[str, Any]:
    """Score this sitting only. Unanswered questions count as wrong."""
    ids = [qid for s in exam.sections for qid in s["question_ids"]]
    latest: dict[str, bool] = {}
    for qid, correct in session.execute(
        select(Attempt.question_id, Attempt.correct)
        .where(Attempt.mode == "exam", Attempt.session_id == exam.id,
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
    if exam.form not in BLUEPRINTS:
        session.execute(insert(ExamRelease).values(form=exam.form, released_day=day)
                        .on_conflict_do_nothing())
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

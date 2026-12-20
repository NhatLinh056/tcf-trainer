"""Daily plan: how much to study today, and which items.

The plan for a day is generated on first request and stored, so it stays the
same all day. Progress (``done``) is recomputed from activity rows whose ``day``
equals the plan's day — the client's local date, never the server clock.

About 70 % of each section comes from the current unit of the learning path;
the rest is adaptive: items the learner should get right about 70 % of the
time, weak and little-practised topics first, failed items again after 2 and
then 7 days.
"""

import math
import random
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, GrammarNote, Passage, Question, Unit
from tcf.content.pool import practice_filter
from tcf.dictation.models import DictationAttempt
from tcf.path.models import LessonView
from tcf.path.service import current_unit, unit_pool
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import get_rating
from tcf.profile.service import get_profile
from tcf.rating import LEVEL_RATING, START_RATING, expected
from tcf.vocab.models import VocabCard, VocabReview
from tcf.vocab.router import pick_new_entries

SHARES = {"listening": 0.25, "dictation": 0.20, "vocab": 0.20, "structures": 0.15,
          "reading": 0.20}
COSTS = {"listening": 1.5, "dictation": 1.0, "structures": 0.75, "reading": 1.5,
         "vocab_review": 0.25, "vocab_new": 0.75}
MAX_NEW_WORDS = 20
TITLES = {
    "vocab_review": "Ôn từ đến hạn", "vocab_new": "Học từ mới", "listening": "Nghe",
    "dictation": "Chép chính tả", "structures": "Ngữ pháp", "reading": "Đọc",
}
KINDS = list(TITLES)
WINDOW_BELOW, WINDOW_ABOVE, WIDEN_STEP, MAX_WIDEN = 75, 100, 100, 3
UNIT_SHARE = 0.70
TARGET_SUCCESS = 0.70
EXPLORE_BELOW = 5  # topic attempts under which a topic gets an exploration bonus
RETRY_DAYS = (2, 7)  # a failed item comes back after 2 days, then 7 after a second failure


def plan_counts(minutes: int, due: int) -> dict[str, int]:
    """Number of items per task for ``minutes`` of study with ``due`` vocabulary reviews."""
    def n(kind: str, share: str) -> int:
        return math.floor(minutes * SHARES[share] / COSTS[kind])

    budget = minutes * SHARES["vocab"]
    review = min(due, math.floor(budget / COSTS["vocab_review"]))
    rest = budget - review * COSTS["vocab_review"]
    return {
        "vocab_review": review,
        "vocab_new": min(MAX_NEW_WORDS, math.floor(rest / COSTS["vocab_new"] + 1e-9)),
        "listening": n("listening", "listening"),
        "dictation": n("dictation", "dictation"),
        "structures": n("structures", "structures"),
        "reading": n("reading", "reading"),
    }


@dataclass
class Pick:
    """Something that is picked as a whole: a question, a passage, or a dictation."""

    id: str
    difficulty: float
    tier: int  # 0 never seen, 1 failed and due for a retry, 2 anything else
    item_ids: list[str] = field(default_factory=list)
    size: int = 1
    topic: str = ""


def _size(picks: list[Pick]) -> int:
    return sum(p.size for p in picks)


def _choose(picks: list[Pick], needed: int, lo: float, hi: float,
            key: dict[str, float]) -> list[Pick]:
    """Fill ``needed`` items: near the level first, widening the window, then anything left.
    Inside each step, picks are taken by (tier, key)."""
    chosen: list[Pick] = []
    taken: set[str] = set()

    def take(pool: list[Pick]) -> bool:
        for pick in sorted(pool, key=lambda p: (p.tier, key[p.id])):
            if _size(chosen) >= needed:
                return True
            if pick.id not in taken:
                chosen.append(pick)
                taken.add(pick.id)
        return _size(chosen) >= needed

    if needed <= 0:
        return []
    for widen in range(MAX_WIDEN + 1):
        low, high = lo - widen * WIDEN_STEP, hi + widen * WIDEN_STEP
        if take([p for p in picks if p.tier < 2 and low <= p.difficulty <= high]):
            return chosen
    take([p for p in picks if p.tier < 2])
    take(picks)
    return chosen


def _window(session: Session, section: str) -> tuple[float, float]:
    rating = get_rating(session, section).rating
    target = LEVEL_RATING[get_profile(session).target_level]
    lo, hi = rating - WINDOW_BELOW, min(rating + WINDOW_ABOVE, target + WINDOW_ABOVE)
    if hi < lo:
        lo = hi - (WINDOW_BELOW + WINDOW_ABOVE)
    return lo, hi


def _question_history(session: Session, day: date) -> dict[str, list[tuple[bool, date]]]:
    """Answers (correct, day) per question up to ``day``, oldest first."""
    history: dict[str, list[tuple[bool, date]]] = {}
    for qid, correct, d in session.execute(
        select(Attempt.question_id, Attempt.correct, Attempt.day)
        .where(Attempt.day <= day).order_by(Attempt.day, Attempt.id)
    ):
        history.setdefault(qid, []).append((correct, d))
    return history


def retry_tier(answers: list[tuple[bool, date]], day: date) -> int:
    """0 never answered; 1 failed and due again (2 days after a first failure, 7 days
    after repeated failures); 2 otherwise."""
    if not answers:
        return 0
    correct, last = answers[-1]
    if correct:
        return 2
    failures = 0
    for was_correct, _ in reversed(answers):
        if was_correct:
            break
        failures += 1
    wait = RETRY_DAYS[0] if failures == 1 else RETRY_DAYS[1]
    return 1 if (day - last).days >= wait else 2


def _picks(session: Session, section: str, day: date) -> list[Pick]:
    if section == "dictation":
        seen = {
            did: float(acc) for did, acc in session.execute(
                select(DictationAttempt.dictation_id, func.avg(DictationAttempt.accuracy))
                .where(DictationAttempt.day <= day).group_by(DictationAttempt.dictation_id)
            )
        }
        picks = []
        for d in session.scalars(select(Dictation).where(practice_filter(Dictation))):
            difficulty = float(LEVEL_RATING[d.level])
            if d.id in seen:
                difficulty += 100 * (0.9 - seen[d.id])
            picks.append(Pick(id=d.id, difficulty=difficulty,
                              tier=0 if d.id not in seen else (1 if seen[d.id] < 0.9 else 2),
                              item_ids=[d.id], size=len(d.sentences)))
        return picks
    history = _question_history(session, day)
    if section == "reading":
        usable = {q.id: q for q in session.scalars(
            select(Question).where(practice_filter(Question), Question.section == "reading"))}
        picks = []
        for p in session.scalars(select(Passage).where(practice_filter(Passage))):
            questions = [usable[q.id] for q in p.questions if q.id in usable]
            if questions:
                tier = min(retry_tier(history.get(q.id, []), day) for q in questions)
                difficulty = sum(q.difficulty for q in questions) / len(questions)
                picks.append(Pick(id=p.id, difficulty=difficulty, tier=tier,
                                  item_ids=[q.id for q in questions], size=len(questions),
                                  topic=questions[0].topic))
        return picks
    return [
        Pick(id=q.id, difficulty=q.difficulty, tier=retry_tier(history.get(q.id, []), day),
             item_ids=[q.id], topic=q.topic)
        for q in session.scalars(
            select(Question).where(practice_filter(Question), Question.section == section)
        )
    ]


def _adaptive_keys(session: Session, section: str, picks: list[Pick],
                   rng: random.Random) -> dict[str, float]:
    """Lower is better: close to a 70 % chance of success, weak topics, unexplored topics."""
    stored = {(r.section, r.topic): r.rating for r in session.scalars(
        select(SkillRating).where(SkillRating.section == section))}
    rating = stored.get((section, ""), START_RATING)
    attempts = dict(session.execute(
        select(Question.topic, func.count(Attempt.id))
        .join(Attempt, Attempt.question_id == Question.id)
        .where(Question.section == section).group_by(Question.topic)
    ).all())
    keys = {}
    for pick in picks:
        fit = abs(expected(rating, pick.difficulty) - TARGET_SUCCESS)
        if pick.topic:
            weak = max(0.0, rating - stored.get((section, pick.topic), rating)) / 100
            explore = 0.5 if attempts.get(pick.topic, 0) < EXPLORE_BELOW else 0.0
        else:
            weak = explore = 0.0
        keys[pick.id] = fit - 0.3 * weak - 0.2 * explore + rng.random() * 1e-6
    return keys


def select_items(
    session: Session, section: str, needed: int, day: date, exclude: set[str] | None = None,
    salt: str = "", unit: Unit | None = None,
) -> list[str]:
    """Item ids for a section (question ids; dictation ids for dictation).

    With a ``unit``, about 70 % come from the unit's pool (unseen first); the adaptive
    selection fills the rest, and the whole gap when the unit pool is short."""
    exclude = exclude or set()
    picks = [p for p in _picks(session, section, day) if not set(p.item_ids) & exclude]
    window_section = "listening" if section == "dictation" else section
    lo, hi = _window(session, window_section)
    rng = random.Random(f"{day.isoformat()}:{section}:{salt}")
    keys = _adaptive_keys(session, window_section, picks, rng)

    chosen: list[Pick] = []
    if unit is not None and needed > 0:
        pool = set(unit_pool(session, unit, section))  # type: ignore[arg-type]
        in_unit = sorted((p for p in picks if pool & set(p.item_ids) or p.id in pool),
                         key=lambda p: (p.tier, keys[p.id]))
        share = math.ceil(UNIT_SHARE * needed)
        for pick in in_unit:
            if _size(chosen) >= share:
                break
            chosen.append(pick)
    taken = {p.id for p in chosen}
    rest = [p for p in picks if p.id not in taken]
    chosen += _choose(rest, needed - _size(chosen), lo, hi, keys)
    return [i for p in chosen for i in p.item_ids]


def _lesson_task(session: Session, unit: Unit | None) -> dict[str, Any] | None:
    """Read the current unit's grammar notes not read yet."""
    if unit is None:
        return None
    viewed = set(session.scalars(select(LessonView.note_id)))
    notes = [n for n in unit.grammar_note_ids if n not in viewed]
    titles = [note.title for n in notes if (note := session.get(GrammarNote, n)) is not None]
    if not titles:
        return None
    return {"kind": "lesson", "title_vi": "Học bài: " + ", ".join(titles),
            "planned": len(notes), "item_ids": notes}


def _new_plan(session: Session, day: date) -> list[dict[str, Any]]:
    profile = get_profile(session)
    now = datetime.now(UTC)
    due_ids = list(session.scalars(
        select(VocabCard.entry_id).where(VocabCard.due <= now).order_by(VocabCard.due)
    ))
    counts = plan_counts(profile.daily_minutes, len(due_ids))
    unit = current_unit(session)
    new_words = pick_new_entries(session, counts["vocab_new"],
                                 theme=unit.theme if unit else None,
                                 level=unit.level if unit else None)
    items: dict[str, list[str]] = {
        "vocab_review": due_ids[: counts["vocab_review"]],
        "vocab_new": [e.id for e in new_words],
    }
    for section in ("listening", "dictation", "structures", "reading"):
        items[section] = select_items(session, section, counts[section], day, unit=unit)

    plan = []
    lesson = _lesson_task(session, unit)
    if lesson is not None:
        plan.append(lesson)
    for kind in KINDS:
        ids = items[kind]
        planned = len(ids)
        if kind == "dictation":
            sizes = dict(session.execute(select(Dictation.id, Dictation.sentences)).all())
            planned = sum(len(sizes[i]) for i in ids)
        plan.append({"kind": kind, "title_vi": TITLES[kind], "planned": planned,
                     "item_ids": ids})
    return plan


def get_plan(session: Session, day: date) -> list[dict[str, Any]]:
    stored = session.get(StudyDay, day)
    if stored is None:
        stored = StudyDay(day=day, plan=_new_plan(session, day))
        session.add(stored)
        session.commit()
    return stored.plan


def _progress(session: Session, task: dict[str, Any], day: date) -> dict[str, Any]:
    kind, item_ids = task["kind"], task["item_ids"]
    if not item_ids:
        return {**task, "done": 0, "remaining_ids": []}
    if kind == "dictation":
        # Dictation counts sentences, not whole items.
        sentences = select(DictationAttempt.dictation_id, DictationAttempt.sentence_index).where(
            DictationAttempt.day == day, DictationAttempt.dictation_id.in_(item_ids))
        done = session.scalar(select(func.count()).select_from(sentences.distinct().subquery()))
        return {**task, "done": min(task["planned"], done or 0)}
    if kind == "lesson":
        stmt = select(LessonView.note_id).where(
            LessonView.day == day, LessonView.note_id.in_(item_ids))
    elif kind in ("vocab_review", "vocab_new"):
        stmt = select(VocabReview.entry_id).where(
            VocabReview.day == day, VocabReview.entry_id.in_(item_ids))
    else:
        stmt = select(Attempt.question_id).where(
            Attempt.day == day, Attempt.mode == "practice", Attempt.question_id.in_(item_ids))
    completed = set(session.scalars(stmt))
    return {**task, "done": min(task["planned"], len(completed)),
            "remaining_ids": [i for i in item_ids if i not in completed]}


def tasks_with_progress(session: Session, day: date) -> list[dict[str, Any]]:
    return [_progress(session, task, day) for task in get_plan(session, day)]


def _completed_any(session: Session, day: date) -> bool:
    stored = session.get(StudyDay, day)
    if stored is None:
        return False
    return any(
        t["planned"] > 0 and _progress(session, t, day)["done"] >= t["planned"]
        for t in stored.plan
    )


def streak(session: Session, day: date) -> int:
    """Consecutive days with at least one completed task, ending today or yesterday."""
    current = day if _completed_any(session, day) else day - timedelta(days=1)
    count = 0
    while _completed_any(session, current):
        count += 1
        current -= timedelta(days=1)
    return count

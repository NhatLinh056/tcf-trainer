"""Daily plan: how much to study today, and which items.

The plan for a day is generated on first request and stored, so it stays the
same all day. Progress (``done``) is recomputed from activity rows whose ``day``
equals the plan's day — the client's local date, never the server clock.
"""

import math
import random
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, Passage, Question
from tcf.content.pool import practice_filter
from tcf.dictation.models import DictationAttempt
from tcf.planner.models import StudyDay
from tcf.practice.models import Attempt
from tcf.practice.service import get_rating
from tcf.profile.service import get_profile
from tcf.rating import LEVEL_RATING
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
class Unit:
    """Something that is picked as a whole: a question, a passage, or a dictation."""

    id: str
    difficulty: float
    tier: int  # 0 never seen, 1 failed more than 2 days ago, 2 anything else
    item_ids: list[str] = field(default_factory=list)
    size: int = 1


def _choose(units: list[Unit], needed: int, lo: float, hi: float, rng: random.Random) -> list[Unit]:
    """Fill ``needed`` items: near the level first, widening the window, then anything left."""
    order = {u.id: rng.random() for u in units}
    chosen: list[Unit] = []
    taken: set[str] = set()

    def take(pool: list[Unit]) -> bool:
        for unit in sorted(pool, key=lambda u: (u.tier, order[u.id])):
            if sum(u.size for u in chosen) >= needed:
                return True
            if unit.id not in taken:
                chosen.append(unit)
                taken.add(unit.id)
        return sum(u.size for u in chosen) >= needed

    if needed <= 0:
        return []
    for widen in range(MAX_WIDEN + 1):
        low, high = lo - widen * WIDEN_STEP, hi + widen * WIDEN_STEP
        if take([u for u in units if u.tier < 2 and low <= u.difficulty <= high]):
            return chosen
    take([u for u in units if u.tier < 2])
    take(units)
    return chosen


def _window(session: Session, section: str) -> tuple[float, float]:
    rating = get_rating(session, section).rating
    target = LEVEL_RATING[get_profile(session).target_level]
    lo, hi = rating - WINDOW_BELOW, min(rating + WINDOW_ABOVE, target + WINDOW_ABOVE)
    if hi < lo:
        lo = hi - (WINDOW_BELOW + WINDOW_ABOVE)
    return lo, hi


def _question_history(session: Session, day: date) -> dict[str, tuple[bool, date]]:
    """Last answer (correct, day) per question, before ``day``."""
    rows = session.execute(
        select(Attempt.question_id, Attempt.correct, Attempt.day)
        .where(Attempt.day <= day).order_by(Attempt.day, Attempt.id)
    )
    return {qid: (correct, d) for qid, correct, d in rows}


def _tier(history: tuple[bool, date] | None, day: date) -> int:
    if history is None:
        return 0
    correct, last = history
    return 1 if not correct and last < day - timedelta(days=2) else 2


def _units(session: Session, section: str, day: date) -> list[Unit]:
    if section == "dictation":
        seen = {
            did: acc for did, acc in session.execute(
                select(DictationAttempt.dictation_id, func.avg(DictationAttempt.accuracy))
                .where(DictationAttempt.day <= day).group_by(DictationAttempt.dictation_id)
            )
        }
        return [
            Unit(id=d.id, difficulty=LEVEL_RATING[d.level],
                 tier=0 if d.id not in seen else (1 if seen[d.id] < 0.9 else 2),
                 item_ids=[d.id], size=len(d.sentences))
            for d in session.scalars(select(Dictation).where(practice_filter(Dictation)))
        ]
    history = _question_history(session, day)
    if section == "reading":
        usable = set(session.scalars(
            select(Question.id).where(practice_filter(Question), Question.section == "reading")))
        units = []
        for p in session.scalars(select(Passage).where(practice_filter(Passage))):
            qids = [q.id for q in p.questions if q.id in usable]
            if qids:
                tier = min(_tier(history.get(q), day) for q in qids)
                units.append(Unit(id=p.id, difficulty=LEVEL_RATING[p.level], tier=tier,
                                  item_ids=qids, size=len(qids)))
        return units
    return [
        Unit(id=q.id, difficulty=q.difficulty, tier=_tier(history.get(q.id), day),
             item_ids=[q.id])
        for q in session.scalars(
            select(Question).where(practice_filter(Question), Question.section == section)
        )
    ]


def select_items(
    session: Session, section: str, needed: int, day: date, exclude: set[str] | None = None,
    salt: str = "",
) -> list[str]:
    """Item ids for a section (question ids; dictation ids for dictation)."""
    exclude = exclude or set()
    units = [u for u in _units(session, section, day) if not set(u.item_ids) & exclude]
    window_section = "listening" if section == "dictation" else section
    lo, hi = _window(session, window_section)
    rng = random.Random(f"{day.isoformat()}:{section}:{salt}")
    return [i for u in _choose(units, needed, lo, hi, rng) for i in u.item_ids]


def _new_plan(session: Session, day: date) -> list[dict[str, Any]]:
    profile = get_profile(session)
    now = datetime.now(UTC)
    due_ids = list(session.scalars(
        select(VocabCard.entry_id).where(VocabCard.due <= now).order_by(VocabCard.due)
    ))
    counts = plan_counts(profile.daily_minutes, len(due_ids))
    items: dict[str, list[str]] = {
        "vocab_review": due_ids[: counts["vocab_review"]],
        "vocab_new": [e.id for e in pick_new_entries(session, counts["vocab_new"])],
    }
    for section in ("listening", "dictation", "structures", "reading"):
        items[section] = select_items(session, section, counts[section], day)

    plan = []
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


def done_count(session: Session, kind: str, item_ids: list[str], day: date) -> int:
    if not item_ids:
        return 0
    if kind in ("vocab_review", "vocab_new"):
        stmt: Any = select(func.count(distinct(VocabReview.entry_id))).where(
            VocabReview.day == day, VocabReview.entry_id.in_(item_ids))
    elif kind == "dictation":
        stmt = select(func.count()).select_from(
            select(DictationAttempt.dictation_id, DictationAttempt.sentence_index)
            .where(DictationAttempt.day == day, DictationAttempt.dictation_id.in_(item_ids))
            .distinct().subquery())
    else:
        stmt = select(func.count(distinct(Attempt.question_id))).where(
            Attempt.day == day, Attempt.mode == "practice", Attempt.question_id.in_(item_ids))
    return int(session.scalar(stmt) or 0)


def tasks_with_progress(session: Session, day: date) -> list[dict[str, Any]]:
    return [
        {**task, "done": min(task["planned"],
                             done_count(session, task["kind"], task["item_ids"], day))}
        for task in get_plan(session, day)
    ]


def _completed_any(session: Session, day: date) -> bool:
    stored = session.get(StudyDay, day)
    if stored is None:
        return False
    return any(
        t["planned"] > 0 and done_count(session, t["kind"], t["item_ids"], day) >= t["planned"]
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

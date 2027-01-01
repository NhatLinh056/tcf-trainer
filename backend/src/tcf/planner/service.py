"""Daily plan: how much to study today, and which items.

The plan for a day is generated on first request and stored, so it stays the
same all day. Progress (``done``) is recomputed from activity rows whose ``day``
equals the plan's day — the client's local date, never the server clock.

About 70 % of each section comes from the current unit of the learning path (its
grammar points and theme, at the learner's own level in that skill);
the rest is adaptive: items the learner should get right about 70 % of the
time, weak and little-practised topics first, failed items again after 2 and
then 7 days.
Mistakes that are due come back in a task of their own.
"""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, GrammarNote, Passage, Question, QuestionBookmark, Unit
from tcf.content.pool import practice_filter
from tcf.dictation.models import DictationAttempt
from tcf.path.models import CheckpointSession, ExternalListening, LessonView
from tcf.path.service import checkpoint_ready, current_unit, unit_pool_tiers
from tcf.planner.models import StudyDay
from tcf.practice.mistakes import due_mistakes
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import get_rating
from tcf.profile.service import get_profile
from tcf.rating import LEVEL_RATING, START_RATING, expected, level_for
from tcf.sources.lexicon import LEVELS
from tcf.vocab.models import VocabCard, VocabReview
from tcf.vocab.router import pick_new_entries

PracticeStatus = Literal["all", "unseen", "mistakes", "bookmarked"]

SHARES = {"listening": 0.25, "dictation": 0.20, "vocab": 0.20, "structures": 0.15,
          "reading": 0.20}
COSTS = {"listening": 1.5, "dictation": 1.0, "structures": 0.75, "reading": 1.5,
         "vocab_review": 0.25, "vocab_new": 0.75, "mistakes": 1.0, "lesson": 5.0,
         "checkpoint": 10.0}  # minutes per item
MISTAKE_SHARE, BACKLOG_SHARE = 0.20, 0.30  # of the day, at most, for mistakes that are due
BACKLOG_DAYS = 3  # days of review waiting before the larger share applies
MAX_NEW_WORDS = 20
TITLES = {
    "vocab_review": "Ôn từ đến hạn", "mistakes": "Ôn lại câu sai", "structures": "Ngữ pháp",
    "listening": "Nghe", "dictation": "Chép chính tả", "reading": "Đọc",
    "vocab_new": "Học từ mới", "checkpoint": "Kiểm tra unit",
}
# What is fading comes first, then the lesson and the grammar that applies it.
ORDER = ["vocab_review", "mistakes", "lesson", "structures", "listening", "dictation",
         "reading", "vocab_new", "checkpoint"]
SKILLS = ("listening", "dictation", "structures", "reading")
WINDOW_BELOW, WINDOW_ABOVE, WIDEN_STEP, MAX_WIDEN = 75, 100, 100, 3
UNIT_SHARE = 0.70
TARGET_SUCCESS = 0.70
EXPLORE_BELOW = 5  # topic attempts under which a topic gets an exploration bonus
STALE_DAYS = 21  # a topic left this long gets the full bonus to come back
REVIEW_DAYS = 7  # an item answered right may come back after a week, once new ones run out
RETRY_DAYS = (2, 7)  # a failed item comes back after 2 days, then 7 after a second failure


def dynamic_shares(
    ratings: dict[str, float], target_level: str, days_left: int | None
) -> dict[str, float]:
    """Adjust daily study shares toward weak skills and final-month exam sprint.

    Returns exact ``SHARES`` when section ratings are equal and ``days_left`` is not
    within the final 28 days.
    """
    del target_level
    result = dict(SHARES)
    secs = ("listening", "structures", "reading")
    vals = {s: ratings[s] for s in secs if s in ratings}
    shifted = False
    if len(vals) == 3:
        strongest = max(vals, key=lambda s: vals[s])
        weakest = min(vals, key=lambda s: vals[s])
        spread = vals[strongest] - vals[weakest]
        if spread >= 30.0:
            delta = min(0.06, spread / 2000.0 * 1.5)
            result[weakest] += delta
            result[strongest] -= delta
            shifted = True
    if days_left is not None and days_left <= 28:
        result["vocab"] -= 0.05
        result["dictation"] -= 0.03
        result["listening"] += 0.04
        result["reading"] += 0.04
        shifted = True
    if not shifted:
        return dict(SHARES)
    clamped = {k: max(0.10, min(0.35, v)) for k, v in result.items()}
    total = sum(clamped.values())
    return {k: v / total for k, v in clamped.items()}


def plan_counts(
    minutes: float, due: int, shares: dict[str, float] | None = None
) -> dict[str, int]:
    """Number of items per task for ``minutes`` of study with ``due`` vocabulary reviews.

    New words stop at ``MAX_NEW_WORDS``; the minutes left over go to the other skills."""
    active = shares or SHARES
    budget = minutes * active["vocab"]
    review = min(due, math.floor(budget / COSTS["vocab_review"]))
    rest = budget - review * COSTS["vocab_review"]
    spare = max(0.0, rest - MAX_NEW_WORDS * COSTS["vocab_new"])
    others = 1 - active["vocab"]

    def n(kind: str, share: str) -> int:
        return math.floor((minutes + spare / others) * active[share] / COSTS[kind] + 1e-9)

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
    last_seen: date | None = None


def _size(picks: list[Pick]) -> int:
    return sum(p.size for p in picks)


def _choose(picks: list[Pick], needed: int, lo: float, hi: float,
            key: dict[str, float], day: date) -> list[Pick]:
    """Fill ``needed`` items: new ones and due retries near the level, then items not seen for
    a week, then new ones further from the level, then anything left, longest unseen first."""
    chosen: list[Pick] = []
    taken: set[str] = set()

    def near(pick: Pick, widen: int) -> bool:
        return (lo - widen * WIDEN_STEP <= pick.difficulty <= hi + widen * WIDEN_STEP)

    def take(pool: list[Pick], order: Callable[[Pick], Any]) -> None:
        for pick in sorted(pool, key=order):
            if _size(chosen) >= needed:
                return
            if pick.id not in taken:
                chosen.append(pick)
                taken.add(pick.id)

    def by_tier(pick: Pick) -> Any:
        return pick.tier, key[pick.id]

    def by_age(pick: Pick) -> Any:
        return pick.last_seen or date.min, key[pick.id]

    fresh = [p for p in picks if p.tier < 2]
    rested = [p for p in picks if p.tier == 2 and p.last_seen is not None
              and (day - p.last_seen).days >= REVIEW_DAYS]
    for widen in range(2):
        take([p for p in fresh if near(p, widen)], by_tier)
    take([p for p in rested if near(p, 1)], by_age)
    for widen in range(2, MAX_WIDEN + 1):
        take([p for p in fresh if near(p, widen)], by_tier)
    take(fresh, by_tier)
    take(picks, by_age)
    return chosen


def _window(session: Session, section: str) -> tuple[float, float]:
    rating = get_rating(session, section).rating
    target = LEVEL_RATING[get_profile(session).target_level]
    lo, hi = rating - WINDOW_BELOW, min(rating + WINDOW_ABOVE, target + WINDOW_ABOVE)
    if hi < lo:
        lo = hi - (WINDOW_BELOW + WINDOW_ABOVE)
    return lo, hi


def _practice_level(session: Session, section: str) -> str:
    """The learner's level in a skill, at most the target."""
    top = LEVELS.index(get_profile(session).target_level)
    own = LEVELS.index(level_for(get_rating(session, section).rating))
    return LEVELS[min(own, top)]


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


def _picks(
    session: Session,
    section: str,
    day: date,
    fmt: str | None = None,
    level: str | None = None,
    topic: str | None = None,
    status: PracticeStatus = "all",
) -> list[Pick]:
    if section == "dictation":
        seen = {
            did: (float(acc), last) for did, acc, last in session.execute(
                select(DictationAttempt.dictation_id, func.avg(DictationAttempt.accuracy),
                       func.max(DictationAttempt.day))
                .where(DictationAttempt.day <= day).group_by(DictationAttempt.dictation_id)
            )
        }
        d_stmt = select(Dictation).where(practice_filter(Dictation))
        if level is not None:
            d_stmt = d_stmt.where(Dictation.level == level)
        if topic is not None:
            d_stmt = d_stmt.where(Dictation.topic == topic)
        picks = []
        for d in session.scalars(d_stmt):
            difficulty = float(LEVEL_RATING[d.level])
            tier, last_seen = 0, None
            if d.id in seen:
                accuracy, last_seen = seen[d.id]
                difficulty += 100 * (0.9 - accuracy)
                tier = 1 if accuracy < 0.9 and (day - last_seen).days >= RETRY_DAYS[0] else 2
            picks.append(Pick(id=d.id, difficulty=difficulty, tier=tier, item_ids=[d.id],
                              size=len(d.sentences), last_seen=last_seen))
        return picks
    history = _question_history(session, day)
    bookmarked_ids = (
        set(session.scalars(select(QuestionBookmark.question_id)))
        if status == "bookmarked"
        else set()
    )

    def matches_status(qid: str) -> bool:
        if status == "unseen":
            return qid not in history
        if status == "mistakes":
            answers = history.get(qid, [])
            return bool(answers) and not answers[-1][0]
        if status == "bookmarked":
            return qid in bookmarked_ids
        return True

    if section == "reading":
        usable = {q.id: q for q in session.scalars(
            select(Question).where(practice_filter(Question), Question.section == "reading"))}
        stmt = select(Passage).where(practice_filter(Passage))
        if fmt is not None:
            stmt = stmt.where(Passage.format == fmt)
        if level is not None:
            stmt = stmt.where(Passage.level == level)
        if topic is not None:
            stmt = stmt.where(Passage.topic == topic)
        picks = []
        for p in session.scalars(stmt):
            questions = [
                usable[q.id] for q in p.questions if q.id in usable and matches_status(q.id)
            ]
            if questions:
                tier = min(retry_tier(history.get(q.id, []), day) for q in questions)
                difficulty = sum(q.difficulty for q in questions) / len(questions)
                picks.append(Pick(id=p.id, difficulty=difficulty, tier=tier,
                                  item_ids=[q.id for q in questions], size=len(questions),
                                  topic=questions[0].topic,
                                  last_seen=max((history[q.id][-1][1] for q in questions
                                                 if q.id in history), default=None)))
        return picks
    q_stmt = select(Question).where(practice_filter(Question), Question.section == section)
    if fmt is not None and section == "listening":
        q_stmt = q_stmt.where(Question.format == fmt)
    if level is not None:
        q_stmt = q_stmt.where(Question.level == level)
    if topic is not None:
        q_stmt = q_stmt.where(Question.topic == topic)
    return [
        Pick(id=q.id, difficulty=q.difficulty, tier=retry_tier(history.get(q.id, []), day),
             item_ids=[q.id], topic=q.topic,
             last_seen=history[q.id][-1][1] if q.id in history else None)
        for q in session.scalars(q_stmt)
        if matches_status(q.id)
    ]


def practice_filters(
    session: Session, section: Literal["listening", "structures", "reading"]
) -> dict[str, Any]:
    """Return available level/format/topic buckets and status counts for custom practice."""
    questions = list(
        session.scalars(
            select(Question).where(practice_filter(Question), Question.section == section)
        )
    )
    q_ids = {q.id for q in questions}
    level_counts: dict[str, int] = {}
    topic_counts: dict[str, int] = {}
    for q in questions:
        level_counts[q.level] = level_counts.get(q.level, 0) + 1
        topic_counts[q.topic] = topic_counts.get(q.topic, 0) + 1

    levels = [
        {"value": lvl, "count": level_counts[lvl]}
        for lvl in LEVELS
        if level_counts.get(lvl, 0) > 0
    ]
    topics = [
        {"value": topic, "count": count}
        for topic, count in sorted(topic_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    formats: list[dict[str, Any]] = []
    if section == "reading":
        reading_rows = session.execute(
            select(Passage.format, func.count(Passage.id))
            .where(practice_filter(Passage))
            .group_by(Passage.format)
            .order_by(func.count(Passage.id).desc(), Passage.format)
        ).all()
        formats = [{"value": str(fmt), "count": int(cnt)} for fmt, cnt in reading_rows if fmt]
    elif section == "listening":
        fmt_counts: dict[str, int] = {}
        for q in questions:
            if q.format:
                fmt_counts[q.format] = fmt_counts.get(q.format, 0) + 1
        formats = [
            {"value": fmt, "count": cnt}
            for fmt, cnt in sorted(fmt_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        ]

    last_correct: dict[str, bool] = {}
    if q_ids:
        for qid, correct in session.execute(
            select(Attempt.question_id, Attempt.correct)
            .where(Attempt.question_id.in_(q_ids))
            .order_by(Attempt.day, Attempt.id)
        ):
            last_correct[qid] = bool(correct)
    bookmarked_ids = (
        set(
            session.scalars(
                select(QuestionBookmark.question_id).where(
                    QuestionBookmark.question_id.in_(q_ids)
                )
            )
        )
        if q_ids
        else set()
    )
    unseen_count = len(q_ids) - len(last_correct)
    mistake_count = sum(1 for right in last_correct.values() if not right)
    return {
        "levels": levels,
        "formats": formats,
        "topics": topics,
        "unseen_count": unseen_count,
        "mistake_count": mistake_count,
        "bookmarked_count": len(bookmarked_ids),
    }


def _adaptive_keys(session: Session, section: str, picks: list[Pick], day: date,
                   rng: random.Random) -> dict[str, float]:
    """Lower is better: close to a 70 % chance of success, weak topics, unexplored topics,
    and topics not practised for a while."""
    stored = {(r.section, r.topic): r.rating for r in session.scalars(
        select(SkillRating).where(SkillRating.section == section))}
    rating = stored.get((section, ""), START_RATING)
    attempts: dict[str, tuple[int, date]] = {
        name: (n, last) for name, n, last in session.execute(
            select(Question.topic, func.count(Attempt.id), func.max(Attempt.day))
            .join(Attempt, Attempt.question_id == Question.id)
            .where(Question.section == section).group_by(Question.topic))}
    keys = {}
    for pick in picks:
        fit = abs(expected(rating, pick.difficulty) - TARGET_SUCCESS)
        if pick.topic:
            weak = max(0.0, rating - stored.get((section, pick.topic), rating)) / 100
            tried, last = attempts.get(pick.topic, (0, day))
            explore = 0.5 if tried < EXPLORE_BELOW else 0.0
            stale = min(1.0, (day - last).days / STALE_DAYS)
        else:
            weak = explore = stale = 0.0
        keys[pick.id] = (fit - 0.3 * weak - 0.2 * explore - 0.15 * stale
                         + rng.random() * 1e-6)
    return keys


def select_items(
    session: Session,
    section: str,
    needed: int,
    day: date,
    exclude: set[str] | None = None,
    salt: str = "",
    unit: Unit | None = None,
    fmt: str | None = None,
    level: str | None = None,
    topic: str | None = None,
    status: PracticeStatus = "all",
) -> list[str]:
    """Item ids for a section (question ids; dictation ids for dictation).

    With a ``unit``, about 70 % come from the unit's pool, as long as it has new items or
    retries due; the adaptive selection fills the rest. Listening, reading and dictation use
    the learner's level in that skill, not the unit's, which follows the weakest skill.
    Items come from easy to hard, as in the exam."""
    exclude = exclude or set()
    picks = [
        p
        for p in _picks(
            session, section, day, fmt=fmt, level=level, topic=topic, status=status
        )
        if not set(p.item_ids) & exclude
    ]
    window_section = "listening" if section == "dictation" else section
    lo, hi = _window(session, window_section)
    rng = random.Random(f"{day.isoformat()}:{section}:{salt}")
    keys = _adaptive_keys(session, window_section, picks, day, rng)

    chosen: list[Pick] = []
    if unit is not None and needed > 0:
        level_now = _practice_level(session, window_section)
        tiers = unit_pool_tiers(session, unit, section, level=level_now)  # type: ignore[arg-type]
        if LEVELS.index(unit.level) > LEVELS.index(level_now):
            # The unit is ahead of this skill: its own level comes after the learner's.
            ahead = unit_pool_tiers(session, unit, section)  # type: ignore[arg-type]
            tiers = {i: t + 2 for i, t in ahead.items()} | tiers

        def unit_tier(pick: Pick) -> int | None:
            matched = [tiers[key] for key in (pick.id, *pick.item_ids) if key in tiers]
            return min(matched) if matched else None

        in_unit = sorted(
            ((p, u_tier) for p in picks
             if p.tier < 2 and (u_tier := unit_tier(p)) is not None),
            key=lambda pair: (pair[0].tier, pair[1], keys[pair[0].id]),
        )
        share = math.ceil(UNIT_SHARE * needed)
        for pick, _u_tier in in_unit:
            if _size(chosen) >= share:
                break
            chosen.append(pick)
    taken = {p.id for p in chosen}
    rest = [p for p in picks if p.id not in taken]
    chosen += _choose(rest, needed - _size(chosen), lo, hi, keys, day)
    chosen.sort(key=lambda p: round(p.difficulty, -1))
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


def _due_ids(session: Session) -> list[str]:
    return list(session.scalars(
        select(VocabCard.entry_id).where(VocabCard.due <= datetime.now(UTC))
        .order_by(VocabCard.due)
    ))


def _day_counts(session: Session, day: date, due: int, mistakes: int) -> dict[str, int]:
    """Items per task for the learner's minutes, weak skills and days left. Mistakes that are
    due take their time first, the rest is shared."""
    profile = get_profile(session)
    ratings = {s: get_rating(session, s).rating for s in ("listening", "structures", "reading")}
    days_left = max(0, (profile.exam_date - day).days) if profile.exam_date else None
    shares = dynamic_shares(ratings, profile.target_level, days_left)
    minutes = profile.daily_minutes
    usual = MISTAKE_SHARE * minutes / COSTS["mistakes"]
    share = BACKLOG_SHARE if mistakes > BACKLOG_DAYS * usual else MISTAKE_SHARE
    review = min(mistakes, math.floor(share * minutes / COSTS["mistakes"] + 1e-9))
    left = minutes - review * COSTS["mistakes"]
    return {"mistakes": review, **plan_counts(left, due, shares=shares)}


def _new_plan(
    session: Session, day: date, *, salt: str = "", exclude: set[str] | None = None
) -> list[dict[str, Any]]:
    due_ids = _due_ids(session)
    wrong_ids = due_mistakes(session, day)
    counts = _day_counts(session, day, len(due_ids), len(wrong_ids))
    unit = current_unit(session)
    new_words = pick_new_entries(session, counts["vocab_new"],
                                 theme=unit.theme if unit else None,
                                 level=unit.level if unit else None)
    items: dict[str, list[str]] = {
        "vocab_review": due_ids[: counts["vocab_review"]],
        "vocab_new": [e.id for e in new_words],
        "mistakes": wrong_ids[: counts["mistakes"]],
    }
    exclude = (exclude or set()) | set(items["mistakes"])
    for section in SKILLS:
        items[section] = select_items(
            session, section, counts[section], day, exclude=exclude, salt=salt, unit=unit
        )

    plan = []
    lesson = _lesson_task(session, unit)
    if lesson is not None:
        plan.append(lesson)
    if unit is not None and checkpoint_ready(session, unit, day):
        plan.append({"kind": "checkpoint", "title_vi": f"{TITLES['checkpoint']}: {unit.title_vi}",
                     "planned": 1, "item_ids": [unit.id]})
    for kind, ids in items.items():
        if kind == "mistakes" and not ids:
            continue
        planned = len(ids)
        if kind == "dictation":
            sizes = dict(session.execute(select(Dictation.id, Dictation.sentences)).all())
            planned = sum(len(sizes[i]) for i in ids)
        plan.append({"kind": kind, "title_vi": TITLES[kind], "planned": planned,
                     "item_ids": ids})
    return sorted(plan, key=lambda t: ORDER.index(t["kind"]))


def regenerate_plan(session: Session, day: date) -> list[dict[str, Any]]:
    """Replace unfinished items in today's plan while keeping already-completed progress."""
    stored = session.get(StudyDay, day)
    salt = f"regen-{datetime.now(UTC).isoformat()}"
    if stored is None:
        fresh = _new_plan(session, day, salt=salt)
        session.add(StudyDay(day=day, plan=fresh))
        session.commit()
        return fresh

    # Reviews and tests are due anyway: asking for other exercises does not replace them.
    fixed = [t for t in stored.plan if t["kind"] in ("mistakes", "checkpoint")]
    kept: dict[str, list[str]] = {}
    old_unfinished: set[str] = set()
    for task in stored.plan:
        prog = _progress(session, task, day)
        remaining = set(prog.get("remaining_ids", []))
        kept[task["kind"]] = [i for i in task["item_ids"] if i not in remaining]
        old_unfinished |= remaining
    old_unfinished |= {i for t in fixed for i in t["item_ids"]}

    fresh = _new_plan(session, day, salt=salt, exclude=old_unfinished)
    merged: list[dict[str, Any]] = list(fixed)
    for task in fresh:
        kind = task["kind"]
        if kind in ("mistakes", "checkpoint"):
            continue
        keep = kept.get(kind, [])
        if kind in SKILLS:
            combined = list(keep)
            for item_id in task["item_ids"]:
                if item_id not in combined:
                    combined.append(item_id)
            target_len = max(len(keep), len(task["item_ids"]))
            if kind == "dictation":
                sizes = dict(session.execute(select(Dictation.id, Dictation.sentences)).all())
                combined = combined[:target_len]
                planned = sum(len(sizes.get(i, ())) for i in combined)
            else:
                combined = combined[:target_len]
                planned = len(combined)
            merged.append({**task, "item_ids": combined, "planned": planned})
        else:
            merged.append(task)
    merged.sort(key=lambda t: ORDER.index(t["kind"]))
    stored.plan = merged
    session.commit()
    return merged


def refresh_plan(session: Session, day: date) -> None:
    """After a change of level: new items for a plan already made for ``day``."""
    if session.get(StudyDay, day) is not None:
        regenerate_plan(session, day)


def _keep(groups: list[list[str]], sizes: dict[str, int], started: set[str],
          target: int) -> list[str]:
    """Items kept when a task now has room for ``target``: everything already started, then
    the others in order. ``groups`` are items that only make sense together (one text)."""
    kept = {i for group in groups if started & set(group) for i in group}
    total = sum(sizes.get(i, 1) for i in kept)
    for group in groups:
        if total >= target:
            break
        if not kept & set(group):
            kept |= set(group)
            total += sum(sizes.get(i, 1) for i in group)
    return [i for group in groups for i in group if i in kept]


def resize_plan(session: Session, day: date) -> None:
    """Fit the plan already made for ``day`` to the learner's new minutes a day.

    Work already started stays, the rest keeps its order: the plan is only cut at the end or
    made longer. Without a plan there is nothing to do; the next one uses the new minutes."""
    stored = session.get(StudyDay, day)
    if stored is None:
        return
    tasks = {t["kind"]: _progress(session, t, day) for t in stored.plan}
    done = {kind: set(t["item_ids"]) - set(t["remaining_ids"]) for kind, t in tasks.items()}
    done["dictation"] = set(session.scalars(
        select(DictationAttempt.dictation_id).where(DictationAttempt.day == day)))
    # Words learned today are due again within minutes; they already count as new words.
    learned = set(tasks["vocab_new"]["item_ids"])
    due_ids = [i for i in _due_ids(session) if i not in learned]
    wrong_ids = due_mistakes(session, day) if "mistakes" in tasks else []
    counts = _day_counts(session, day, len(set(due_ids) | done["vocab_review"]),
                         len(set(wrong_ids) | done.get("mistakes", set())))
    unit = current_unit(session)
    dictation_sizes = {did: len(sentences) for did, sentences in session.execute(
        select(Dictation.id, Dictation.sentences))}
    passages = dict(session.execute(select(Question.id, Question.passage_id).where(
        Question.id.in_(tasks["reading"]["item_ids"]))).all())

    plan = []
    for task in stored.plan:
        kind = task["kind"]
        if kind not in counts:  # the lesson does not depend on the minutes
            plan.append(task)
            continue
        by_group: dict[str, list[str]] = {}
        for item_id in task["item_ids"]:
            key = (passages.get(item_id) if kind == "reading" else None) or item_id
            by_group.setdefault(key, []).append(item_id)
        sizes = dictation_sizes if kind == "dictation" else {}
        ids = _keep(list(by_group.values()), sizes, done[kind], counts[kind])
        missing = counts[kind] - sum(sizes.get(i, 1) for i in ids)
        if missing > 0:
            if kind == "vocab_review":
                ids += [i for i in due_ids if i not in ids][:missing]
            elif kind == "mistakes":
                taken = {i for t in stored.plan for i in t["item_ids"]}
                ids += [i for i in wrong_ids if i not in taken][:missing]
            elif kind == "vocab_new":
                fresh = pick_new_entries(session, missing + len(ids),
                                         theme=unit.theme if unit else None,
                                         level=unit.level if unit else None)
                ids += [e.id for e in fresh if e.id not in ids][:missing]
            else:
                ids += select_items(session, kind, missing, day,
                                    exclude=set(ids) | set(tasks.get("mistakes", {})
                                                           .get("item_ids", [])),
                                    salt="resize", unit=unit)
        plan.append({**task, "item_ids": ids, "planned": sum(sizes.get(i, 1) for i in ids)})
    stored.plan = plan


def get_plan(session: Session, day: date) -> list[dict[str, Any]]:
    stored = session.get(StudyDay, day)
    if stored is None:
        session.execute(
            insert(StudyDay)
            .values(day=day, plan=_new_plan(session, day))
            .on_conflict_do_nothing(index_elements=["day"])
        )
        session.commit()
        stored = session.get(StudyDay, day)
        assert stored is not None
    return stored.plan


def _progress(session: Session, task: dict[str, Any], day: date) -> dict[str, Any]:
    kind, item_ids = task["kind"], task["item_ids"]
    if not item_ids:
        return {**task, "done": 0, "remaining_ids": []}
    if kind == "dictation":
        # Dictation counts finalized sentences, not unfinished wrong guesses.
        done_by_id = dict(session.execute(
            select(
                DictationAttempt.dictation_id,
                func.count(func.distinct(DictationAttempt.sentence_index)),
            )
            .where(
                DictationAttempt.day == day,
                DictationAttempt.dictation_id.in_(item_ids),
                DictationAttempt.final.is_(True),
            )
            .group_by(DictationAttempt.dictation_id)
        ).all())
        sizes = {
            did: len(sentences)
            for did, sentences in session.execute(
                select(Dictation.id, Dictation.sentences).where(Dictation.id.in_(item_ids))
            ).all()
        }
        done = sum(done_by_id.values())
        return {
            **task,
            "done": min(task["planned"], done),
            "remaining_ids": [i for i in item_ids if done_by_id.get(i, 0) < sizes.get(i, 0)],
        }
    if kind == "checkpoint":
        stmt = select(CheckpointSession.unit_id).where(
            CheckpointSession.day == day, CheckpointSession.finished.is_(True),
            CheckpointSession.unit_id.in_(item_ids))
    elif kind == "lesson":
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
    tasks = [_progress(session, task, day) for task in get_plan(session, day)]
    for task in tasks:
        left = max(0, task["planned"] - task["done"])
        task["minutes"] = math.ceil(left * COSTS[task["kind"]])
    return tasks


def external_minutes(session: Session, day: date) -> int:
    """Total minutes of outside listening logged on ``day``."""
    total = session.scalar(
        select(func.coalesce(func.sum(ExternalListening.minutes), 0))
        .where(ExternalListening.day == day)
    )
    return int(total or 0)


def _completed_any(session: Session, day: date) -> bool:
    if external_minutes(session, day) >= 10:
        return True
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

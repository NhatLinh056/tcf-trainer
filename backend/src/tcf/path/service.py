"""The learning path: units in order, where the learner starts, pace and checkpoints.

A unit is one or two grammar notes practised on a theme at one level. The path
holds every active unit up to the target level. Units below the learner's
starting level can be skipped by passing their checkpoint.
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, Question, Unit
from tcf.content.pool import practice_filter
from tcf.path.models import CheckpointSession, UnitProgress
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import SECTIONS
from tcf.profile.service import get_profile
from tcf.rating import START_RATING, level_for

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
CHECKPOINT_SIZE = 10
CHECKPOINT_QUOTAS: dict["PoolSection", int] = {"structures": 5, "listening": 3, "reading": 2}
PASS_SCORE = 0.80
MOCK_WEEKS = 4
MINUTES_PER_WEEKLY_UNIT = 30  # 60 minutes a day are enough for two units a week
READY_ANSWERS, READY_SHARE = 8, 0.70  # grammar practised before the checkpoint is offered
READY_ANYWAY = 20  # answers after which it is offered whatever the results
RETRY_CHECKPOINT_DAYS = 2
DONE = ("passed", "skipped")

Status = Literal["done", "current", "locked", "skippable"]
PoolSection = Literal["structures", "listening", "reading", "dictation"]


@dataclass
class UnitView:
    unit: Unit
    status: Status
    best_score: float | None


@dataclass
class Pace:
    units_left: int
    weeks_needed: int  # at the current minutes a day
    weeks_left: float | None
    per_week: float | None
    warning: str | None


@dataclass
class CheckpointResult:
    score: float
    passed: bool
    status: str


def learner_start_level(session: Session) -> str:
    """The level of the learner's weakest section (reads ratings, never creates them)."""
    stored = {r.section: r.rating for r in session.scalars(
        select(SkillRating).where(SkillRating.topic == "", SkillRating.section.in_(SECTIONS)))}
    return level_for(min(stored.get(s, START_RATING) for s in SECTIONS))


def _rank(level: str) -> int:
    return LEVELS.index(level)


def path_units(session: Session) -> list[UnitView]:
    target = _rank(get_profile(session).target_level)
    start = _rank(learner_start_level(session))
    units = sorted(
        (u for u in session.scalars(select(Unit).where(Unit.active.is_(True)))
         if _rank(u.level) <= target),
        key=lambda u: (_rank(u.level), u.order, u.id),
    )
    progress = {p.unit_id: p for p in session.scalars(select(UnitProgress))}
    done_ranks = [
        _rank(u.level) for u in units
        if (p := progress.get(u.id)) is not None and p.status in DONE
    ]
    learning_ranks = [
        _rank(u.level) for u in units
        if (p := progress.get(u.id)) is not None and p.status == "learning"
    ]
    if learning_ranks and (not done_ranks or max(learning_ranks) >= max(done_ranks)):
        effective_start = max(learning_ranks)
    elif done_ranks:
        effective_start = max(start, max(done_ranks))
    else:
        effective_start = start
    views: list[UnitView] = []
    current_found = False
    for unit in units:
        p = progress.get(unit.id)
        best = p.best_score if p else None
        status: Status
        if p is not None and p.status in DONE:
            status = "done"
        elif _rank(unit.level) < effective_start:
            status = "skippable"
        elif not current_found:
            status, current_found = "current", True
        else:
            status = "locked"
        views.append(UnitView(unit, status, best))
    if not current_found:
        # Already above the target: work on what is left, the highest level first.
        left = [v for v in views if v.status == "skippable"]
        if left:
            max(left, key=lambda v: _rank(v.unit.level)).status = "current"
    return views


def current_unit(session: Session) -> Unit | None:
    return next((v.unit for v in path_units(session) if v.status == "current"), None)


def pace(session: Session, day: date) -> Pace:
    """Units still to study per week before the last four weeks, kept for mock exams,
    against what the learner's minutes a day allow."""
    units_left = sum(v.status in ("current", "locked") for v in path_units(session))
    profile = get_profile(session)
    exam_date, minutes = profile.exam_date, profile.daily_minutes
    capacity = minutes / MINUTES_PER_WEEKLY_UNIT
    weeks_needed = ceil(units_left / capacity)
    if exam_date is None:
        return Pace(units_left, weeks_needed, None, None, None)
    weeks_left = round((exam_date - day).days / 7 - MOCK_WEEKS, 2)
    if weeks_left <= 0:
        return Pace(units_left, weeks_needed, weeks_left, None, "Đã vào giai đoạn thi thử")
    per_week = round(units_left / weeks_left, 2)
    warning = None
    if per_week > capacity:
        warning = (f"Cần khoảng {ceil(per_week)} unit mỗi tuần để kịp ngày thi, nhưng với "
                   f"{minutes} phút mỗi ngày thì cần {weeks_needed} tuần mới xong. Hãy tăng "
                   "thời gian học mỗi ngày hoặc hạ trình độ mục tiêu.")
    return Pace(units_left, weeks_needed, weeks_left, per_week, warning)


def _pool_tiers(session: Session, unit: Unit, section: PoolSection,
                level: str | None = None) -> list[tuple[str, int]]:
    """(id, tier) for the unit's items; tier 0 is a close match, tier 1 a fallback.

    ``level`` replaces the unit's level for listening, reading and dictation."""
    if section == "structures":
        rows = session.execute(
            select(Question.id, Question.level).where(
                practice_filter(Question), Question.section == "structures",
                Question.grammar_note_id.in_(unit.grammar_note_ids))
        ).all()
        return sorted(((qid, int(level != unit.level)) for qid, level in rows),
                      key=lambda r: (r[1], r[0]))
    model = Dictation if section == "dictation" else Question
    query = select(model.id, model.topic).where(practice_filter(model),
                                                model.level == (level or unit.level))
    if model is Question:
        query = query.where(Question.section == section)
    rows = session.execute(query).all()
    return sorted(((item_id, int(topic != unit.theme)) for item_id, topic in rows),
                  key=lambda r: (r[1], r[0]))


def unit_pool_tiers(session: Session, unit: Unit, section: PoolSection,
                    level: str | None = None) -> dict[str, int]:
    """Map item id -> tier (0 close match, 1 fallback) for a unit's practice pool."""
    return dict(_pool_tiers(session, unit, section, level))


def unit_pool(session: Session, unit: Unit, section: PoolSection) -> list[str]:
    """Practice items for a unit, closest matches first.

    Structures: questions on the unit's grammar notes, same level first.
    Listening, reading, dictation: same level, the unit's theme first.
    """
    return [item_id for item_id, _ in _pool_tiers(session, unit, section)]


def checkpoint_ids(session: Session, unit: Unit, day: date) -> list[str]:
    """Ten questions for the unit's checkpoint: 5 structures, 3 listening, 2 reading when
    available. Close matches first, then unseen, then least recently seen; ties are
    broken the same way for the whole day."""
    rng = random.Random(f"{unit.id}:{day.isoformat()}")
    last_seen = dict(session.execute(
        select(Attempt.question_id, func.max(Attempt.day)).group_by(Attempt.question_id)
    ).all())

    def ordered(section: PoolSection) -> list[str]:
        tiers = _pool_tiers(session, unit, section)
        keyed = [(tier, qid in last_seen, last_seen.get(qid, date.min), rng.random(), qid)
                 for qid, tier in tiers]
        return [row[-1] for row in sorted(keyed)]

    lists = {section: ordered(section) for section in CHECKPOINT_QUOTAS}
    chosen: list[str] = []
    for section, quota in CHECKPOINT_QUOTAS.items():
        chosen += lists[section][:quota]
        lists[section] = lists[section][quota:]
    leftovers = [qid for section in CHECKPOINT_QUOTAS for qid in lists[section]]
    chosen += leftovers[:CHECKPOINT_SIZE - len(chosen)]
    return chosen


def checkpoint_ready(session: Session, unit: Unit, day: date) -> bool:
    """Whether the learner has practised the unit's grammar enough to take its checkpoint:
    mostly right lately, or a lot of answers. A failed try needs two days of practice first."""
    progress = session.get(UnitProgress, unit.id)
    if progress is not None and progress.status in DONE:
        return False
    if session.scalar(select(CheckpointSession.id).where(
            CheckpointSession.unit_id == unit.id, CheckpointSession.finished.is_(True),
            CheckpointSession.day > day - timedelta(days=RETRY_CHECKPOINT_DAYS)).limit(1)):
        return False
    answers = list(session.scalars(
        select(Attempt.correct).join(Question, Question.id == Attempt.question_id)
        .where(Question.grammar_note_id.in_(unit.grammar_note_ids), Attempt.mode == "practice",
               Attempt.day <= day)
        .order_by(Attempt.day.desc(), Attempt.id.desc()).limit(READY_ANYWAY)))
    recent = answers[:10]
    return len(answers) >= READY_ANYWAY or (
        len(answers) >= READY_ANSWERS and sum(recent) >= READY_SHARE * len(recent))


def start_unit(session: Session, unit_id: str, day: date) -> UnitProgress:
    # One unit can have concurrent sittings, even before a progress row exists.
    session.get(Unit, unit_id, with_for_update=True)
    progress = session.get(UnitProgress, unit_id, with_for_update=True)
    if progress is None:
        progress = UnitProgress(unit_id=unit_id, status="learning", started_day=day)
        session.add(progress)
    return progress


def finish_checkpoint(session: Session, unit_id: str, question_ids: list[str],
                      day: date, session_id: int) -> CheckpointResult:
    test = session.get(CheckpointSession, session_id, with_for_update=True)
    if test is None or test.unit_id != unit_id or test.day != day:
        raise HTTPException(422, "Lượt kiểm tra không khớp.")
    if test.finished:
        raise HTTPException(409, "Đã chấm lượt kiểm tra này.")
    if len(question_ids) != CHECKPOINT_SIZE or set(question_ids) != set(test.question_ids):
        raise HTTPException(422, "Danh sách câu hỏi không khớp với đề đã cấp.")
    answers = list(session.scalars(select(Attempt.correct).where(
        Attempt.mode == "checkpoint", Attempt.session_id == test.id,
        Attempt.question_id.in_(test.question_ids),
    )))
    if len(answers) != CHECKPOINT_SIZE:
        raise HTTPException(409, "Chưa trả lời đủ 10 câu.")
    test.finished = True
    score = sum(answers) / CHECKPOINT_SIZE
    passed = score >= PASS_SCORE

    # One unit can have concurrent sittings, even before a progress row exists.
    session.get(Unit, unit_id, with_for_update=True)
    progress = session.get(UnitProgress, unit_id, with_for_update=True)
    if progress is None:
        progress = UnitProgress(unit_id=unit_id, status="skipped" if passed else "learning",
                                started_day=None if passed else day)
        session.add(progress)
    elif passed and progress.status == "learning":
        progress.status = "passed"
    if passed and progress.finished_day is None:
        progress.finished_day = day
    progress.best_score = max(progress.best_score or 0.0, score)
    session.commit()
    return CheckpointResult(score, passed, progress.status)

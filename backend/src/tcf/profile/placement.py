"""Where the learner starts: a short mixed test across A2, B1 and B2, or a level they choose."""

import random
from itertools import zip_longest

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import Question, Unit
from tcf.content.pool import practice_filter
from tcf.path.models import UnitProgress
from tcf.practice.models import Attempt, SkillRating
from tcf.practice.service import SECTIONS, get_rating
from tcf.rating import LEVEL_RATING, MAX_RATING, MIN_RATING

PLACEMENT_SIZE = {"listening": 7, "structures": 6, "reading": 7}
PLACEMENT_LEVELS = ("A2", "B1", "B2")


def placement_question_ids(session: Session) -> list[str]:
    """Up to 7 listening, 6 structures and 7 reading questions, easy to hard per section,
    drawn at random on every call. Questions never answered come first, so a retake does
    not repeat the last test; questions on one text stay together."""
    rng = random.Random()
    answered = set(session.scalars(select(Attempt.question_id).distinct()))
    ids: list[str] = []
    for section, size in PLACEMENT_SIZE.items():
        rows = session.scalars(
            select(Question).where(
                practice_filter(Question), Question.section == section,
                Question.level.in_(PLACEMENT_LEVELS),
            ).order_by(Question.passage_id, Question.id)
        ).all()
        order = {key: rng.random() for key in {q.passage_id or q.id for q in rows}}
        rows = sorted(rows, key=lambda q: order[q.passage_id or q.id])
        picked = []
        for seen in (False, True):
            buckets = [[q for q in rows if q.level == level and (q.id in answered) == seen]
                       for level in PLACEMENT_LEVELS]
            # Round-robin across levels so every level is represented when possible.
            picked += [q for group in zip_longest(*buckets) for q in group if q is not None]
        picked = picked[:size]
        picked.sort(key=lambda q: (PLACEMENT_LEVELS.index(q.level), order[q.passage_id or q.id]))
        ids += [q.id for q in picked]
    return ids


def set_level(session: Session, level: str) -> None:
    """Put every section at ``level``, as chosen by the learner.

    Topic ratings move by the same amount, so weak topics stay weak. Units in progress at
    another level are closed: the path starts again from the chosen level.
    """
    for section in SECTIONS:
        rating = get_rating(session, section)
        shift = LEVEL_RATING[level] - rating.rating
        rating.rating = LEVEL_RATING[level]
        for topic in session.scalars(select(SkillRating).where(
                SkillRating.section == section, SkillRating.topic != "")):
            topic.rating = max(MIN_RATING, min(MAX_RATING, topic.rating + shift))
    for progress in session.scalars(
        select(UnitProgress).join(Unit, Unit.id == UnitProgress.unit_id)
        .where(UnitProgress.status == "learning", Unit.level != level)
    ):
        session.delete(progress)
    session.flush()

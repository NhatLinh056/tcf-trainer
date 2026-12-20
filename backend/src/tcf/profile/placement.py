"""Choosing the placement test: a short mixed test spread across A2, B1 and B2."""

from itertools import zip_longest

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import Question
from tcf.content.pool import practice_filter
from tcf.practice.models import Attempt

PLACEMENT_SIZE = {"listening": 7, "structures": 6, "reading": 7}
PLACEMENT_LEVELS = ("A2", "B1", "B2")


def placement_question_ids(session: Session) -> list[str]:
    """Up to 7 listening, 6 structures and 7 reading questions, easy to hard per section.
    Questions never answered come first, so a retake does not repeat the last test."""
    answered = set(session.scalars(select(Attempt.question_id).distinct()))
    ids: list[str] = []
    for section, size in PLACEMENT_SIZE.items():
        rows = session.scalars(
            select(Question).where(
                practice_filter(Question), Question.section == section,
                Question.level.in_(PLACEMENT_LEVELS),
            ).order_by(Question.passage_id, Question.id)
        ).all()
        picked = []
        for seen in (False, True):
            buckets = [[q for q in rows if q.level == level and (q.id in answered) == seen]
                       for level in PLACEMENT_LEVELS]
            # Round-robin across levels so every level is represented when possible.
            picked += [q for group in zip_longest(*buckets) for q in group if q is not None]
        picked = picked[:size]
        picked.sort(key=lambda q: (PLACEMENT_LEVELS.index(q.level), q.passage_id or "", q.id))
        ids += [q.id for q in picked]
    return ids

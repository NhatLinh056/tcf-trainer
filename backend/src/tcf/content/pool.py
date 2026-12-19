"""Which content may be used for practice.

Every selector (daily plan, extra practice, placement, dictation list, learning
path) filters through here, so held-out exam items and flagged questions cannot
leak into practice by one forgotten ``where`` clause.
"""

from typing import Any

from sqlalchemy import ColumnElement, and_, or_, select

from tcf.content.models import Question
from tcf.exam.models import ExamRelease


def practice_filter(model: Any) -> ColumnElement[bool]:
    """Active rows that are practice items, or exam items of a released form."""
    released = select(ExamRelease.form)
    condition = and_(
        model.active.is_(True),
        or_(model.split == "practice", model.exam_form.in_(released)),
    )
    if model is Question:
        condition = and_(condition, Question.flagged.is_(False))
    return condition

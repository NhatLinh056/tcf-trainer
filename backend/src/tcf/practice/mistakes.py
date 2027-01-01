"""The mistake notebook: every wrong answer comes back until it is right on two later days.

A wrong answer is due after 2 days. Right then, it is due once more a week later; right again,
it leaves the notebook. A new failure at any point starts over. An answer given the same day
as the mistake does not count, since the learner has just seen the key.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.orm import Session

from tcf.content.models import Question
from tcf.content.pool import practice_filter
from tcf.exam.models import ExamSession
from tcf.path.models import CheckpointSession
from tcf.practice.models import Attempt, SkillRating
from tcf.rating import START_RATING

WAIT_DAYS = (2, 7)  # before the first and the second right answer
TOO_HARD = 150  # points above the learner: reviewed after everything else


@dataclass(frozen=True)
class MistakeState:
    wrong_count: int
    stage: int  # right answers on separate days since the last failure
    last_day: date
    due: date | None  # None once remembered

    @property
    def open(self) -> bool:
        return self.due is not None


def mistake_state(answers: Iterable[tuple[bool, date]]) -> MistakeState | None:
    """State after ``answers`` (correct, day), oldest first; None if never wrong."""
    wrong = stage = 0
    counted = last = None
    for correct, day in answers:
        last = day
        if not correct:
            wrong, stage, counted = wrong + 1, 0, day
        elif counted is not None and day > counted:
            stage, counted = stage + 1, day
    if counted is None or last is None:
        return None
    due = counted + timedelta(days=WAIT_DAYS[stage]) if stage < len(WAIT_DAYS) else None
    return MistakeState(wrong, min(stage, len(WAIT_DAYS)), last, due)


def reviewed_attempts() -> ColumnElement[bool]:
    """Answers that count: practice, and tests once they are finished."""
    exams = select(ExamSession.id).where(ExamSession.finished_at.is_not(None))
    checkpoints = select(CheckpointSession.id).where(CheckpointSession.finished.is_(True))
    return or_(
        Attempt.mode == "practice",
        and_(Attempt.mode == "exam", Attempt.session_id.in_(exams)),
        and_(Attempt.mode == "checkpoint", Attempt.session_id.in_(checkpoints)),
    )


def mistake_states(session: Session, section: str | None = None) -> dict[str, MistakeState]:
    """Every question ever answered wrong that may still be practised."""
    stmt = (select(Attempt.question_id, Attempt.correct, Attempt.day)
            .join(Question, Question.id == Attempt.question_id)
            .where(reviewed_attempts(), practice_filter(Question))
            .order_by(Attempt.day, Attempt.id))
    if section is not None:
        stmt = stmt.where(Question.section == section)
    answers: dict[str, list[tuple[bool, date]]] = {}
    for qid, correct, day in session.execute(stmt):
        answers.setdefault(qid, []).append((correct, day))
    states = {qid: mistake_state(rows) for qid, rows in answers.items()}
    return {qid: state for qid, state in states.items() if state is not None}


def open_mistakes(session: Session) -> dict[str, MistakeState]:
    return {qid: s for qid, s in mistake_states(session).items() if s.open}


def due_mistakes(session: Session, day: date) -> list[str]:
    """Mistakes to review on ``day``, longest due first; questions far above the learner's
    level wait until the end, and questions on the same text stay together."""
    due = {qid: s.due for qid, s in open_mistakes(session).items() if s.due and s.due <= day}
    ratings = {r.section: r.rating for r in session.scalars(
        select(SkillRating).where(SkillRating.topic == ""))}
    keys: dict[str, tuple[bool, date]] = {}
    group: dict[str, str] = {}
    for q in session.scalars(select(Question).where(Question.id.in_(due))):
        hard = q.difficulty > ratings.get(q.section, START_RATING) + TOO_HARD
        group[q.id] = q.passage_id or q.id
        key = (hard, due[q.id] or day)
        keys[group[q.id]] = min(keys.get(group[q.id], key), key)
    return sorted(group, key=lambda qid: (*keys[group[qid]], group[qid], qid))

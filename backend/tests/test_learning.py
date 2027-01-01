"""Spaced review of mistakes, checkpoints in the daily plan, and generated mock exams."""

from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Question, Unit
from tcf.exam.models import ExamRelease, ExamSession
from tcf.exam.service import BLUEPRINTS, suggest_exam
from tcf.path.models import CheckpointSession, UnitProgress
from tcf.path.service import checkpoint_ready
from tcf.planner.models import StudyDay
from tcf.planner.service import get_plan, resize_plan, select_items
from tcf.practice.mistakes import mistake_state, open_mistakes
from tcf.practice.models import Attempt
from tcf.profile.service import get_profile
from tests.helpers import make_questions

DAY = date(2027, 1, 10)


def _d(n: int) -> date:
    return date(2027, 1, n)


def _answer(session: Session, qid: str, correct: bool, day: date, mode: str = "practice",
            session_id: int | None = None) -> None:
    session.add(Attempt(question_id=qid, chosen=0 if correct else 1, correct=correct, mode=mode,
                        day=day, session_id=session_id))
    session.flush()


@pytest.mark.parametrize(("answers", "stage", "due"), [
    ([(False, 1)], 0, 3),
    ([(False, 1), (True, 1)], 0, 3),  # right straight after seeing the answer proves nothing
    ([(False, 1), (True, 3)], 1, 10),
    ([(False, 1), (True, 3), (True, 3)], 1, 10),
    ([(False, 1), (True, 3), (False, 10)], 0, 12),
    ([(False, 1), (True, 3), (True, 10)], 2, None),
])
def test_mistake_leaves_after_two_right_days(
    answers: list[tuple[bool, int]], stage: int, due: int | None
) -> None:
    state = mistake_state([(ok, _d(n)) for ok, n in answers])
    assert state is not None
    assert (state.stage, state.due) == (stage, _d(due) if due else None)


def test_never_wrong_is_not_a_mistake() -> None:
    assert mistake_state([(True, _d(1))]) is None


def test_mistakes_of_a_finished_exam_are_reviewed(session: Session) -> None:
    done, running = make_questions(session, "structures", "A2", 2)
    for sid, finished in ((1, datetime.now(UTC)), (2, None)):
        session.add(ExamSession(id=sid, form="MIX", day=_d(1), started_at=datetime.now(UTC),
                                finished_at=finished, attempt_floor=0, sections=[]))
    _answer(session, done, False, _d(1), "exam", 1)
    _answer(session, running, False, _d(1), "exam", 2)
    assert set(open_mistakes(session)) == {done}


def test_plan_has_due_mistakes_once(session: Session) -> None:
    ids = make_questions(session, "structures", "A2", 60)
    for qid in ids[:30]:
        _answer(session, qid, False, _d(5))
    _answer(session, ids[30], False, _d(9))  # not due before the 11th
    tasks = {t["kind"]: t for t in get_plan(session, DAY)}
    review = tasks["mistakes"]["item_ids"]
    assert len(review) == 12  # a fifth of 60 minutes
    assert set(review) <= set(ids[:30])
    assert not set(review) & set(tasks["structures"]["item_ids"])


def test_a_long_backlog_of_mistakes_gets_more_time(session: Session) -> None:
    for qid in make_questions(session, "structures", "A2", 60)[:40]:
        _answer(session, qid, False, _d(5))
    tasks = {t["kind"]: t for t in get_plan(session, DAY)}
    assert len(tasks["mistakes"]["item_ids"]) == 18


def test_shorter_day_shortens_the_review(session: Session) -> None:
    for qid in make_questions(session, "structures", "A2", 60)[:20]:
        _answer(session, qid, False, _d(5))
    before = {t["kind"]: t for t in get_plan(session, DAY)}
    get_profile(session).daily_minutes = 30
    resize_plan(session, DAY)
    after = {t["kind"]: t for t in get_plan(session, DAY)}
    assert after["mistakes"]["item_ids"] == before["mistakes"]["item_ids"][:9]


def test_new_exercises_keep_the_review(client: TestClient, session: Session) -> None:
    for qid in make_questions(session, "structures", "A2", 60)[:20]:
        _answer(session, qid, False, _d(5))
    before = {t["kind"]: t for t in get_plan(session, DAY)}
    client.post("/api/today/regenerate", json={"day": "2027-01-10"})
    after = {t["kind"]: t for t in get_plan(session, DAY)}
    assert after["mistakes"] == before["mistakes"]
    assert not set(after["structures"]["item_ids"]) & set(after["mistakes"]["item_ids"])


def test_no_mistake_task_without_due_mistakes(session: Session) -> None:
    make_questions(session, "structures", "A2", 20)
    assert "mistakes" not in {t["kind"] for t in get_plan(session, DAY)}


def test_mistakes_endpoint_tells_when_each_is_due(client: TestClient, session: Session) -> None:
    a, b = make_questions(session, "structures", "A2", 2)
    _answer(session, a, False, _d(1))
    _answer(session, b, False, _d(1))
    _answer(session, b, True, _d(3))
    rows = {r["question_id"]: r for r in client.get("/api/practice/mistakes").json()}
    assert (rows[a]["stage"], rows[a]["due_day"]) == (0, "2027-01-03")
    assert (rows[b]["stage"], rows[b]["due_day"]) == (1, "2027-01-10")
    count = client.get("/api/review-counts", params={"day": "2027-01-04"}).json()["mistakes"]
    assert count == 1


def test_items_go_from_easy_to_hard(session: Session) -> None:
    make_questions(session, "listening", "B1", 6)
    make_questions(session, "listening", "A2", 6)
    chosen = select_items(session, "listening", 10, DAY)
    levels = [session.get(Question, i).difficulty for i in chosen]  # type: ignore[union-attr]
    assert levels == sorted(levels) and len(set(levels)) == 2


def test_plan_starts_with_review_and_follows_lesson_with_grammar(session: Session) -> None:
    _unit(session)
    for qid in make_questions(session, "listening", "A2", 20)[:3]:
        _answer(session, qid, False, _d(1))
    kinds = [t["kind"] for t in get_plan(session, DAY)]
    assert kinds == ["vocab_review", "mistakes", "lesson", "structures", "listening",
                     "dictation", "reading", "vocab_new"]


def _unit(session: Session) -> tuple[Unit, list[str]]:
    session.add(GrammarNote(id="gn-x", level="A2", title="X", body_md="-", active=True))
    session.flush()
    unit = Unit(id="unit-x", level="A2", order=1, title_vi="X", grammar_note_ids=["gn-x"],
                theme="travail", active=True)
    session.add(unit)
    ids = make_questions(session, "structures", "A2", 30)
    for q in session.scalars(select(Question).where(Question.id.in_(ids))):
        q.grammar_note_id = "gn-x"
    session.flush()
    return unit, ids


def test_checkpoint_enters_the_plan_when_ready(client: TestClient, session: Session) -> None:
    unit, ids = _unit(session)
    session.add(UnitProgress(unit_id=unit.id, status="learning", started_day=_d(7)))
    for qid in ids[:7]:
        _answer(session, qid, True, _d(8))
    assert not checkpoint_ready(session, unit, DAY)
    _answer(session, ids[7], True, _d(9))
    assert checkpoint_ready(session, unit, DAY)
    assert client.get("/api/path", params={"day": "2027-01-10"}).json()["units"][0]["ready"]
    tasks = client.get("/api/today", params={"day": "2027-01-10"}).json()["tasks"]
    assert tasks[-1]["kind"] == "checkpoint"
    assert (tasks[-1]["item_ids"], tasks[-1]["planned"], tasks[-1]["done"]) == ([unit.id], 1, 0)

    test = CheckpointSession(unit_id=unit.id, question_ids=[], day=DAY, finished=True)
    session.add(test)
    session.flush()
    tasks = client.get("/api/today", params={"day": "2027-01-10"}).json()["tasks"]
    assert tasks[-1]["done"] == 1
    assert not checkpoint_ready(session, unit, _d(11))  # practise before another try
    assert checkpoint_ready(session, unit, _d(12))


def test_checkpoint_waits_for_accuracy(session: Session) -> None:
    unit, ids = _unit(session)
    session.add(UnitProgress(unit_id=unit.id, status="learning", started_day=_d(7)))
    for i, qid in enumerate(ids[:10]):
        _answer(session, qid, i % 2 == 0, _d(8))
    assert not checkpoint_ready(session, unit, DAY)
    for i, qid in enumerate(ids[10:20]):
        _answer(session, qid, i % 2 == 0, _d(9))
    assert checkpoint_ready(session, unit, DAY)  # enough practice: let the learner try


def _exam_pool(session: Session) -> None:
    for section, levels in BLUEPRINTS["MIX"].items():
        for level, n in levels.items():
            make_questions(session, section, level, n * 2)


def test_mixed_exam_follows_the_real_layout(client: TestClient, session: Session) -> None:
    _exam_pool(session)
    seen = session.scalars(select(Question.id).where(
        Question.section == "structures", Question.level == "B1").order_by(Question.id)).first()
    assert seen
    _answer(session, seen, True, _d(5))
    forms = {f["form"]: f for f in client.get("/api/exams").json()}
    assert forms["MIX"]["counts"] == {"listening": 29, "structures": 18, "reading": 29}
    started = client.post("/api/exams/MIX/start", json={"day": "2027-01-10"}).json()
    for part in started["sections"]:
        levels = [session.get(Question, i).level for i in part["question_ids"]]  # type: ignore[union-attr]
        want = BLUEPRINTS["MIX"][part["section"]]
        assert {lv: levels.count(lv) for lv in want} == want
        assert levels == sorted(levels)
        assert seen not in part["question_ids"]
    done = client.post(f"/api/exams/{started['session_id']}/finish", json={"day": "2027-01-10"})
    assert done.status_code == 200
    assert session.get(ExamRelease, "MIX") is None


def test_short_exam_has_shorter_sections(client: TestClient, session: Session) -> None:
    _exam_pool(session)
    started = client.post("/api/exams/MINI/start", json={"day": "2027-01-10"}).json()
    assert [(s["minutes"], len(s["question_ids"])) for s in started["sections"]] == [
        (9, 10), (5, 6), (16, 10)]


def test_mixed_exam_needs_a_full_pool(client: TestClient, session: Session) -> None:
    make_questions(session, "structures", "A2", 20)
    assert client.get("/api/exams").json() == []
    assert client.post("/api/exams/MIX/start", json={"day": "2027-01-10"}).status_code == 404


def test_exam_is_suggested_weekly_in_the_last_month(session: Session) -> None:
    _exam_pool(session)
    assert suggest_exam(session, DAY, None) is None  # has only just started
    assert suggest_exam(session, DAY, 20) == "MIX"
    session.add(ExamSession(form="MIX", day=_d(5), started_at=datetime.now(UTC),
                            finished_at=datetime.now(UTC), attempt_floor=0, sections=[]))
    session.flush()
    assert suggest_exam(session, DAY, 20) is None
    assert suggest_exam(session, _d(12), 18) == "MIX"
    assert suggest_exam(session, _d(12), 1) is None  # rest before the exam
    assert suggest_exam(session, _d(30), 90) is None
    assert suggest_exam(session, date(2027, 2, 3), 90) == "MIX"


def test_first_exam_is_suggested_after_two_weeks(session: Session) -> None:
    _exam_pool(session)
    for n in range(1, 15):
        session.add(StudyDay(day=_d(n), plan=[]))
    session.flush()
    assert suggest_exam(session, _d(15), None) == "MIX"


def test_tasks_say_how_long_they_take(client: TestClient, session: Session) -> None:
    make_questions(session, "listening", "A2", 20)
    tasks = {t["kind"]: t
             for t in client.get("/api/today", params={"day": "2027-01-10"}).json()["tasks"]}
    assert tasks["listening"]["minutes"] == 15

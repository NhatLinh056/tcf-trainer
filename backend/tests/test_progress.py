from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Question
from tcf.exam.models import ExamSession
from tcf.practice.models import Attempt
from tests.helpers import make_questions


def test_progress_uses_readable_lesson_name(client: TestClient, session: Session) -> None:
    session.add(GrammarNote(id="gn-test", title="Le futur", level="B1", body_md="-"))
    qid = make_questions(session, "structures", "B1", 1)[0]
    question = session.get(Question, qid)
    assert question
    question.topic = question.grammar_note_id = "gn-test"
    session.add(Attempt(question_id=qid, chosen=1, correct=False,
                        mode="practice", day=date(2027, 1, 10)))
    session.flush()
    data = client.get("/api/stats/progress?day=2027-01-10").json()
    assert data["topics"][0]["topic"] == "Le futur"


def test_progress_local_weeks_weak_topics_and_history(client: TestClient, session: Session) -> None:
    today = date(2027, 1, 10)
    url = f"/api/stats/progress?day={today}"
    empty = client.get(url)
    assert empty.status_code == 200
    assert empty.json()["topics"] == [] and empty.json()["exams"] == []
    qid = make_questions(session, "listening", "B1", 1)[0]
    for days, right in [(-1, True), (0, False), (1, False), (6, True), (7, True),
                        (27, True), (28, False)]:
        session.add(Attempt(question_id=qid, chosen=int(not right), correct=right,
                            mode="practice", day=today - timedelta(days=days)))
    now = datetime.now(UTC)
    for finished in (True, False):
        session.add(ExamSession(form="A", day=today, started_at=now, attempt_floor=0,
                                finished_at=now if finished else None, sections=[],
                                result={"sections": [{"section": "listening", "total": 29,
                                                      "correct": 8, "answered": 29, "score": 271,
                                                      "se": 33, "level": "A2"}]}))
    session.flush()
    data = client.get(url).json()
    assert [(w["correct"], w["total"]) for w in data["weeks"]] == [(1, 1), (0, 0), (1, 1), (1, 3)]
    assert data["topics"] == [{"section": "listening", "topic": "t", "correct": 3, "total": 5}]
    assert data["target_level"] == "B1" and data["target_score"] == 300
    assert len(data["exams"]) == 1
    assert data["exams"][0]["sections"][0]["score"] == 271
    assert data["readiness"] is not None
    assert len(data["elo_history"]) >= 1


def test_mistakes_notebook_excludes_fixed_by_default(client: TestClient, session: Session) -> None:
    q1, q2 = make_questions(session, "structures", "B1", 2)
    session.add_all([
        Attempt(question_id=q1, chosen=1, correct=False, mode="practice", day=date(2027, 1, 9)),
        Attempt(question_id=q2, chosen=1, correct=False, mode="practice", day=date(2027, 1, 8)),
        Attempt(question_id=q2, chosen=0, correct=True, mode="practice", day=date(2027, 1, 10)),
        Attempt(question_id=q2, chosen=0, correct=True, mode="practice", day=date(2027, 1, 17)),
    ])
    session.flush()
    active = client.get("/api/practice/mistakes").json()
    assert [m["question_id"] for m in active] == [q1]
    assert active[0]["wrong_count"] == 1
    all_rows = client.get("/api/practice/mistakes", params={"include_fixed": True}).json()
    assert {m["question_id"] for m in all_rows} == {q1, q2}

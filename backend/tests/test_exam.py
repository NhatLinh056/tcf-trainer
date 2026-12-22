"""Mock exams: held-out forms, a Rasch score estimate, and release to practice."""

import math
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import Question
from tcf.exam.models import ExamRelease
from tcf.exam.service import rasch_estimate
from tcf.planner.service import select_items
from tcf.practice.models import SkillRating
from tcf.rating import LEVEL_RATING, MAX_RATING, MIN_RATING, level_for

DAY = "2027-05-01"


def test_rasch_known_values() -> None:
    theta, se = rasch_estimate([300, 400], [True, False])
    assert math.isclose(theta, 350, abs_tol=0.5)
    theta4, se4 = rasch_estimate([300, 400, 300, 400], [True, False, True, False])
    assert math.isclose(theta4, 350, abs_tol=0.5) and se4 < se
    worse, _ = rasch_estimate([300, 400, 450], [True, False, False])
    better, _ = rasch_estimate([300, 400, 450], [True, False, True])
    assert better > worse


def test_rasch_extremes_clamped() -> None:
    assert rasch_estimate([300, 350], [True, True])[0] == MAX_RATING
    assert rasch_estimate([300, 350], [False, False])[0] == MIN_RATING


def _exam_questions(session: Session) -> dict[str, list[str]]:
    ids: dict[str, list[str]] = {}
    for section, n in (("listening", 3), ("structures", 2), ("reading", 2)):
        for i in range(n):
            qid = f"ex-{section[:2]}-{i}"
            session.add(Question(
                id=qid, section=section, level="B1", topic="t", prompt="?",
                options=["a", "b", "c", "d"], answer=0, explanation_vi="-",
                difficulty=LEVEL_RATING["B1"] + 50 * (n - i), split="exam", exam_form="A",
                active=True))
            ids.setdefault(section, []).append(qid)
    session.flush()
    return ids


def test_overlapping_exams_are_isolated(client: TestClient, session: Session) -> None:
    _exam_questions(session)
    a, b = [client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
            for _ in range(2)]
    attempt = {"mode": "exam", "question_id": "ex-li-0", "day": DAY, "chosen": 0}
    assert client.post("/api/attempts", json={**attempt, "session_id": a}).status_code == 200
    empty = client.post(f"/api/exams/{b}/finish", json={"day": DAY}).json()
    assert empty["sections"][0]["answered"] == 0
    assert client.post("/api/attempts", json=attempt).status_code == 422
    for sid in (a, b):
        assert client.post("/api/attempts", json={**attempt, "session_id": sid}).status_code == 409
    scored = client.post(f"/api/exams/{a}/finish", json={"day": DAY}).json()
    assert scored["sections"][0]["correct"] == 1


def test_exam_list_and_start(client: TestClient, session: Session) -> None:
    _exam_questions(session)
    assert client.get("/api/exams").json() == [
        {"form": "A", "counts": {"listening": 3, "structures": 2, "reading": 2}, "taken": False,
         "released": False}]
    started = client.post("/api/exams/A/start", json={"day": DAY}).json()
    sections = started["sections"]
    assert [(s["section"], s["minutes"]) for s in sections] == [
        ("listening", 25), ("structures", 15), ("reading", 45)]
    assert sections[0]["question_ids"] == ["ex-li-2", "ex-li-1", "ex-li-0"]  # easiest first
    assert client.post("/api/exams/Z/start", json={"day": DAY}).status_code == 404


def test_exam_attempts_do_not_change_difficulty(client: TestClient, session: Session) -> None:
    _exam_questions(session)
    before = session.get(Question, "ex-li-0")
    assert before is not None
    difficulty = before.difficulty
    sid = client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
    attempt = {"question_id": "ex-li-0", "chosen": 1, "mode": "exam", "day": DAY,
               "session_id": sid}
    assert client.post("/api/attempts", json=attempt).status_code == 200
    session.refresh(before)
    assert before.difficulty == difficulty
    assert session.query(SkillRating).count() == 0
    summary = client.get("/api/stats/summary", params={"day": DAY}).json()
    assert summary["listening"]["rating"] == 250


def test_finish_releases_form_to_practice(client: TestClient, session: Session) -> None:
    ids = _exam_questions(session)
    assert not set(select_items(session, "listening", 10, date(2027, 5, 1)))
    # An exam answer made before this session does not count.
    earlier = client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
    client.post("/api/attempts", json={"question_id": "ex-li-2", "chosen": 0, "mode": "exam",
                                       "day": DAY, "session_id": earlier})
    session_id = client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
    for qid in ids["listening"][:2]:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "exam",
                                           "day": DAY, "session_id": session_id})
    client.post("/api/attempts", json={"question_id": "ex-st-0", "chosen": 3, "mode": "exam",
                                       "day": DAY, "session_id": session_id})
    result = client.post(f"/api/exams/{session_id}/finish", json={"day": DAY}).json()
    by_section = {s["section"]: s for s in result["sections"]}
    assert (by_section["listening"]["correct"], by_section["listening"]["total"]) == (2, 3)
    assert by_section["structures"]["correct"] == 0
    assert by_section["structures"]["score"] == MIN_RATING
    listening = by_section["listening"]
    assert MIN_RATING < listening["score"] < MAX_RATING and listening["se"] > 0
    assert listening["level"] == level_for(listening["score"])
    assert session.get(ExamRelease, "A") is not None
    assert client.get("/api/exams").json()[0]["taken"] is True
    assert set(ids["listening"]) <= set(
        select_items(session, "listening", 10, date(2027, 5, 2)))
    again = client.post(f"/api/exams/{session_id}/finish", json={"day": DAY})
    assert again.status_code == 409


def test_active_exam_and_abandon(client: TestClient, session: Session) -> None:
    _exam_questions(session)
    assert client.get("/api/exams/active").json() is None
    sid = client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
    client.post("/api/attempts", json={"question_id": "ex-li-2", "chosen": 0, "mode": "exam",
                                       "day": DAY, "session_id": sid})
    active = client.get("/api/exams/active").json()
    assert active["session_id"] == sid
    assert active["form"] == "A"
    assert active["answered_ids"] == ["ex-li-2"]

    assert client.delete(f"/api/exams/{sid}").status_code == 204
    assert client.get("/api/exams/active").json() is None
    assert session.get(ExamRelease, "A") is None


def test_exam_review_only_after_finish(client: TestClient, session: Session) -> None:
    _exam_questions(session)
    sid = client.post("/api/exams/A/start", json={"day": DAY}).json()["session_id"]
    client.post("/api/attempts", json={"question_id": "ex-li-2", "chosen": 1, "mode": "exam",
                                       "day": DAY, "session_id": sid})
    assert client.get(f"/api/exams/{sid}/review").status_code == 409
    client.post(f"/api/exams/{sid}/finish", json={"day": DAY})
    review = client.get(f"/api/exams/{sid}/review").json()
    assert len(review) == 1
    assert review[0]["question"]["id"] == "ex-li-2"
    assert review[0]["chosen"] == 1
    assert review[0]["result"]["answer"] == 0
    assert review[0]["result"]["correct"] is False

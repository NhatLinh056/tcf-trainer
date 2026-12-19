from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import DAY, make_questions

LEVEL_ORDER = {"A2": 0, "B1": 1, "B2": 2}


def _seed_pool(session: Session) -> None:
    for section in ("listening", "structures", "reading"):
        for level in ("A2", "B1", "B2"):
            make_questions(session, section, level, 5)


def test_default_profile(client: TestClient) -> None:
    profile = client.get("/api/profile").json()
    assert profile["target_level"] == "B1"
    assert profile["daily_minutes"] == 60
    assert profile["exam_date"] is None
    assert profile["placement_done"] is False
    assert profile["ignore_punct"] is True
    assert profile["ignore_accents"] is False


def test_update_profile(client: TestClient) -> None:
    body = {"target_level": "B2", "exam_date": "2027-06-01", "daily_minutes": 45,
            "ignore_punct": False, "ignore_accents": True}
    updated = client.put("/api/profile", json=body).json()
    assert updated["target_level"] == "B2"
    assert updated["exam_date"] == "2027-06-01"
    assert client.get("/api/profile").json()["daily_minutes"] == 45


def test_invalid_target_level_422(client: TestClient) -> None:
    body = {"target_level": "A1", "exam_date": None, "daily_minutes": 60,
            "ignore_punct": True, "ignore_accents": False}
    assert client.put("/api/profile", json=body).status_code == 422
    body["target_level"] = "B1"
    body["daily_minutes"] = 5
    assert client.put("/api/profile", json=body).status_code == 422


def test_placement_composition(client: TestClient, session: Session) -> None:
    _seed_pool(session)
    ids = client.get("/api/placement").json()["question_ids"]
    by_section = {"li": [], "st": [], "re": []}
    for qid in ids:
        by_section[qid[:2]].append(qid)
    assert [len(by_section[s]) for s in ("li", "st", "re")] == [7, 6, 7]
    for qids in by_section.values():
        levels = [LEVEL_ORDER[q.split("-")[1].upper()] for q in qids]
        assert levels == sorted(levels)
        assert set(levels) == {0, 1, 2}


def test_placement_small_pool_returns_available(client: TestClient, session: Session) -> None:
    make_questions(session, "listening", "B1", 2)
    ids = client.get("/api/placement").json()["question_ids"]
    assert len(ids) == 2


def test_placement_complete(client: TestClient, session: Session) -> None:
    _seed_pool(session)
    qid = client.get("/api/placement").json()["question_ids"][0]
    client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "placement",
                                       "day": DAY})
    result = client.post("/api/placement/complete", json={"day": DAY}).json()
    assert result["listening"]["rating"] > 250
    assert result["structures"]["level"] == "A2"
    assert client.get("/api/profile").json()["placement_done"] is True


def test_thin_sections_reported_for_c1(client: TestClient, session: Session) -> None:
    make_questions(session, "structures", "C1", 25)
    body = {"target_level": "C1", "exam_date": None, "daily_minutes": 60,
            "ignore_punct": True, "ignore_accents": False}
    profile = client.put("/api/profile", json=body).json()
    assert "structures" not in profile["thin_sections"]
    assert {"listening", "reading", "dictation"} <= set(profile["thin_sections"])

import json
from pathlib import Path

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


def _answer_placement(client: TestClient, ids: list[str]) -> None:
    for qid in ids:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "placement",
                                           "day": DAY})


def test_placement_retake_prefers_unanswered_questions(client: TestClient,
                                                       session: Session) -> None:
    _seed_pool(session)
    first = client.get("/api/placement").json()["question_ids"]
    _answer_placement(client, first)
    second = client.get("/api/placement").json()["question_ids"]
    assert len(second) == len(first)
    assert set(first).isdisjoint(second)


def test_restart_placement_saves_a_backup_and_reopens_the_test(
        client: TestClient, session: Session, tmp_path: Path) -> None:
    from tcf.config import Settings, get_settings
    from tcf.practice.models import Attempt

    client.app.dependency_overrides[get_settings] = lambda: Settings(  # type: ignore[attr-defined]
        data_dir=tmp_path, audio_dir=tmp_path / "audio")
    _seed_pool(session)
    _answer_placement(client, client.get("/api/placement").json()["question_ids"][:1])
    client.post("/api/placement/complete", json={"day": DAY})

    response = client.post("/api/placement/restart", json={"day": DAY})
    assert response.status_code == 200, response.text
    saved = tmp_path / "backups" / response.json()["backup_file"]
    backup = json.loads(saved.read_text(encoding="utf-8"))
    assert backup["profile"]["placement_done"] is True and len(backup["attempts"]) == 1
    assert client.get("/api/profile").json()["placement_done"] is False
    assert session.query(Attempt).count() == 1  # progress is kept


# --- Random placement test -------------------------------------------------------------

def test_placement_draws_a_different_test_each_time(client: TestClient, session: Session) -> None:
    for section in ("listening", "structures", "reading"):
        for level in ("A2", "B1", "B2"):
            make_questions(session, section, level, 30)
    drawn = {tuple(client.get("/api/placement").json()["question_ids"]) for _ in range(5)}
    assert len(drawn) == 5
    assert {len(ids) for ids in drawn} == {20}


def test_placement_keeps_questions_of_one_text_together(
        client: TestClient, session: Session) -> None:
    from tcf.content.models import Question

    for level in ("A2", "B1", "B2"):
        make_questions(session, "reading", level, 30)
    for _ in range(5):
        ids = client.get("/api/placement").json()["question_ids"]
        texts = [session.get_one(Question, qid).passage_id for qid in ids]
        assert len(set(texts)) == 3  # one text per level, not seven texts to read
        assert texts == sorted(texts, key=texts.index)


# --- Choosing the current level instead of taking the test -------------------------------

def _set_level(client: TestClient, tmp_path: Path, level: str) -> dict:
    from tcf.config import Settings, get_settings

    client.app.dependency_overrides[get_settings] = lambda: Settings(  # type: ignore[attr-defined]
        data_dir=tmp_path, audio_dir=tmp_path / "audio")
    response = client.post("/api/placement/level", json={"level": level, "day": DAY})
    assert response.status_code == 200, response.text
    return response.json()


def test_choosing_a_level_replaces_the_test(
        client: TestClient, session: Session, tmp_path: Path) -> None:
    result = _set_level(client, tmp_path, "B1")
    assert {s: r["level"] for s, r in result["levels"].items()} == {
        "listening": "B1", "structures": "B1", "reading": "B1"}
    assert client.get("/api/profile").json()["placement_done"] is True
    assert client.get("/api/path", params={"day": DAY}).json()["start_level"] == "B1"
    assert result["backup_file"] is None and not (tmp_path / "backups").exists()


def test_unknown_level_is_rejected(client: TestClient) -> None:
    assert client.post("/api/placement/level",
                       json={"level": "Z9", "day": DAY}).status_code == 422


def test_changing_the_level_later_backs_up_and_keeps_weak_topics(
        client: TestClient, session: Session, tmp_path: Path) -> None:
    from tcf.practice.models import SkillRating

    _set_level(client, tmp_path, "A2")
    session.add(SkillRating(section="reading", topic="santé", rating=210))
    session.flush()
    result = _set_level(client, tmp_path, "B1")
    assert (tmp_path / "backups" / result["backup_file"]).exists()
    # 40 points under the section before, 40 points under it after.
    assert session.get_one(SkillRating, ("reading", "santé")).rating == 310


def test_changing_the_level_moves_the_path(
        client: TestClient, session: Session, tmp_path: Path) -> None:
    from tcf.content.models import Unit
    from tcf.path.models import UnitProgress

    for level in ("A2", "B1"):
        session.add(Unit(id=f"u-{level}", level=level, order=1, title_vi=level,
                         grammar_note_ids=[], theme="t", active=True))
    session.flush()
    session.add(UnitProgress(unit_id="u-A2", status="learning"))
    session.flush()
    _set_level(client, tmp_path, "B1")
    units = client.get("/api/path", params={"day": DAY}).json()["units"]
    assert {u["id"]: u["status"] for u in units} == {"u-A2": "skippable", "u-B1": "current"}


def test_changing_the_level_changes_todays_plan(
        client: TestClient, session: Session, tmp_path: Path) -> None:
    make_questions(session, "structures", "A2", 40)
    make_questions(session, "structures", "B2", 40)

    def planned() -> list[str]:
        tasks = client.get("/api/today", params={"day": DAY}).json()["tasks"]
        return next(t["item_ids"] for t in tasks if t["kind"] == "structures")

    client.put("/api/profile", json={"target_level": "B2", "exam_date": None, "daily_minutes": 60,
                                     "ignore_punct": True, "ignore_accents": False})
    assert all("-a2-" in qid for qid in planned())
    _set_level(client, tmp_path, "B2")
    assert all("-b2-" in qid for qid in planned())

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, VocabEntry
from tcf.planner.models import StudyDay
from tcf.planner.service import plan_counts
from tcf.vocab import srs
from tcf.vocab.models import VocabCard
from tests.helpers import make_questions

DAY = "2027-01-10"


def _tasks(client: TestClient, day: str = DAY) -> dict[str, dict]:
    body = client.get("/api/today", params={"day": day}).json()
    return {t["kind"]: t for t in body["tasks"]}


def _seed_full_pool(session: Session) -> None:
    for section in ("listening", "structures", "reading"):
        for level in ("A2", "B1"):
            make_questions(session, section, level, 15)
    for i in range(6):
        session.add(Dictation(id=f"di-a2-gen-{i}", level="A2", topic="t", title="T", voice="f1",
                              sentences=["Un.", "Deux.", "Trois.", "Quatre."],
                              audio_keys=[None] * 4, active=True))
    for i in range(30):
        session.add(VocabEntry(id=f"vo-a2-gen-{i:03d}", fr=f"mot{i}", vi="từ", pos="noun",
                               level="A2", theme="t", source="content", active=True))
    session.flush()


def _due_cards(session: Session, n: int) -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    for i in range(n):
        entry_id = f"vo-a2-gen-{i:03d}"
        session.add(VocabCard(entry_id=entry_id, card=srs.new_card(past), due=past))
    session.flush()


def test_plan_counts_formula() -> None:
    assert plan_counts(60, due=0) == {
        "vocab_review": 0, "vocab_new": 16, "listening": 10, "dictation": 12,
        "structures": 12, "reading": 8,
    }
    counts = plan_counts(60, due=30)
    assert (counts["vocab_review"], counts["vocab_new"]) == (30, 6)
    assert plan_counts(60, due=500)["vocab_review"] == 48


def test_counts_for_60_minutes_no_due(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    tasks = _tasks(client)
    assert tasks["listening"]["planned"] == 10
    assert tasks["structures"]["planned"] == 12
    assert tasks["dictation"]["planned"] >= 12
    assert tasks["reading"]["planned"] >= 8
    assert tasks["vocab_new"]["planned"] == 16
    assert tasks["vocab_review"]["planned"] == 0


def test_vocab_split_with_30_due(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    _due_cards(session, 30)
    tasks = _tasks(client)
    assert tasks["vocab_review"]["planned"] == 30
    assert tasks["vocab_new"]["planned"] == 0  # all 30 entries already have cards


def test_plan_stable_within_day(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    first = _tasks(client)
    second = _tasks(client)
    assert first["listening"]["item_ids"] == second["listening"]["item_ids"]
    assert session.get(StudyDay, date(2027, 1, 10)) is not None


def test_done_counts_by_client_day(client: TestClient, session: Session) -> None:
    """Review Focus 3: the client's local day decides, never the server clock."""
    _seed_full_pool(session)
    qid = _tasks(client)["structures"]["item_ids"][0]
    client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "practice",
                                       "day": DAY})
    assert _tasks(client)["structures"]["done"] == 1
    assert _tasks(client, "2027-01-09")["structures"]["done"] == 0


def test_dictation_done_counts_sentences(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    did = _tasks(client)["dictation"]["item_ids"][0]
    for index in (0, 1):
        client.post(f"/api/dictations/{did}/sentences/{index}/check",
                    json={"typed": "un", "day": DAY})
    assert _tasks(client)["dictation"]["done"] == 2


def test_empty_pool_returns_zero_planned(client: TestClient) -> None:
    """Review Focus 4: no content at all is not an error."""
    body = client.get("/api/today", params={"day": DAY}).json()
    assert all(t["planned"] == 0 for t in body["tasks"])
    assert body["streak"] == 0


def test_window_widens_when_short(client: TestClient, session: Session) -> None:
    """Review Focus 4: too few items near the learner's level → take harder/easier ones."""
    make_questions(session, "listening", "A2", 3)
    make_questions(session, "listening", "B2", 10)
    ids = _tasks(client)["listening"]["item_ids"]
    assert len(ids) == 10
    assert sum("-b2-" in i for i in ids) == 7


def test_prefers_unseen_over_answered(client: TestClient, session: Session) -> None:
    ids = make_questions(session, "structures", "A2", 14)
    for qid in ids[:4]:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "practice",
                                           "day": "2027-01-01"})
    planned = _tasks(client)["structures"]["item_ids"]
    assert len(planned) == 12
    assert set(ids[4:]) <= set(planned)


def test_days_left(client: TestClient) -> None:
    client.put("/api/profile", json={"target_level": "B1", "exam_date": "2027-06-01",
                                     "daily_minutes": 60, "ignore_punct": True,
                                     "ignore_accents": False})
    body = client.get("/api/today", params={"day": DAY}).json()
    assert body["days_left"] == (date(2027, 6, 1) - date(2027, 1, 10)).days


def test_streak_counts_back_from_yesterday(client: TestClient, session: Session) -> None:
    make_questions(session, "structures", "A2", 40)
    for day in ("2027-01-07", "2027-01-08", "2027-01-09"):
        for qid in _tasks(client, day)["structures"]["item_ids"]:
            client.post("/api/attempts", json={"question_id": qid, "chosen": 0,
                                               "mode": "practice", "day": day})
    body = client.get("/api/today", params={"day": DAY}).json()
    assert body["streak"] == 3


def test_practice_next_excludes_planned_items(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    planned = set(_tasks(client)["structures"]["item_ids"])
    extra = client.get("/api/practice/next",
                       params={"section": "structures", "count": 5, "day": DAY}).json()
    assert len(extra["item_ids"]) == 5
    assert not planned & set(extra["item_ids"])


def test_learn_specific_entries(client: TestClient, session: Session) -> None:
    _seed_full_pool(session)
    wanted = _tasks(client)["vocab_new"]["item_ids"][:2]
    learned = client.post("/api/vocab/learn",
                          json={"count": 2, "day": DAY, "entry_ids": wanted}).json()
    assert [e["id"] for e in learned] == wanted

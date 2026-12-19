"""Exam items and flagged questions never reach practice until released or fixed."""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.importer import import_packs, load_packs
from tcf.content.models import Dictation, Passage, Question
from tcf.exam.models import ExamRelease
from tcf.planner.service import select_items
from tcf.profile.placement import placement_question_ids
from tests.helpers import DAY, make_questions
from tests.test_schemas_v2 import _dictation, _pack, _reading

TODAY = date.fromisoformat(DAY)


@pytest.fixture()
def exam_items(session: Session) -> None:
    """One exam question per section plus an exam passage and dictation, form A."""
    for section in ("listening", "structures"):
        qid = make_questions(session, section, "B1", 1, start=900)[0]
        q = session.get(Question, qid)
        assert q is not None
        q.split, q.exam_form = "exam", "A"
    session.add(Passage(id="re-b1-exam", level="B1", topic="t", format="notice", title="T",
                        text="Texte.", split="exam", exam_form="A", active=True))
    session.flush()
    session.add(Question(id="re-b1-exam-q1", section="reading", level="B1", topic="t",
                         prompt="?", options=["a", "b", "c", "d"], answer=0,
                         explanation_vi="-", passage_id="re-b1-exam", difficulty=350,
                         split="exam", exam_form="A", active=True))
    session.add(Dictation(id="di-b1-exam", level="B1", topic="t", title="T", voice="f1",
                          sentences=["Une phrase."], audio_keys=[None], split="exam",
                          exam_form="A", active=True))
    session.flush()


EXAM_IDS = {"li-b1-gen-900", "st-b1-gen-900", "re-b1-exam-q1", "di-b1-exam"}


def _everything_selectable(session: Session, client: TestClient) -> set[str]:
    ids: set[str] = set()
    for section in ("listening", "structures", "reading", "dictation"):
        ids |= set(select_items(session, section, 50, TODAY))
        res = client.get("/api/practice/next", params={"section": section, "day": DAY,
                                                         "count": 50})
        ids |= set(res.json()["item_ids"])
    ids |= set(placement_question_ids(session))
    ids |= {d["id"] for d in client.get("/api/dictations").json()}
    return ids


@pytest.mark.usefixtures("exam_items")
def test_exam_items_never_selected(session: Session, client: TestClient) -> None:
    assert not EXAM_IDS & _everything_selectable(session, client)


@pytest.mark.usefixtures("exam_items")
def test_released_form_becomes_practice(session: Session, client: TestClient) -> None:
    session.add(ExamRelease(form="A", released_day=TODAY))
    session.flush()
    assert _everything_selectable(session, client) >= EXAM_IDS


def test_flagged_question_never_selected(session: Session, client: TestClient) -> None:
    ids = make_questions(session, "structures", "B1", 3)
    res = client.post(f"/api/questions/{ids[0]}/flag", json={"reason": "hai đáp án đúng",
                                                             "day": DAY})
    assert res.status_code == 200
    assert ids[0] not in _everything_selectable(session, client)
    assert set(ids[1:]) <= _everything_selectable(session, client)


def test_reimport_keeps_flag(tmp_path: Path, session: Session, client: TestClient) -> None:
    _pack(tmp_path, "reading", [_reading()])
    import_packs(session, load_packs(tmp_path))
    client.post("/api/questions/re-b1-9001-q1/flag", json={"reason": "x", "day": DAY})
    import_packs(session, load_packs(tmp_path))
    q = session.get(Question, "re-b1-9001-q1")
    assert q is not None and q.flagged


def test_item_moved_to_exam_by_reimport_disappears(
    tmp_path: Path, session: Session, client: TestClient
) -> None:
    _pack(tmp_path, "reading", [_reading()])
    _pack(tmp_path, "dictation", [_dictation()])
    import_packs(session, load_packs(tmp_path))
    assert {"re-b1-9001-q1", "di-b1-9001"} <= _everything_selectable(session, client)

    _pack(tmp_path, "reading", [_reading(split="exam", exam_form="B")])
    _pack(tmp_path, "dictation", [_dictation(split="exam", exam_form="B")])
    import_packs(session, load_packs(tmp_path))
    assert not {"re-b1-9001-q1", "di-b1-9001"} & _everything_selectable(session, client)

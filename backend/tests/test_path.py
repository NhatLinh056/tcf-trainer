"""The learning path: units, where the learner starts, pace, unit pools and checkpoints."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import GrammarNote, Question, Unit
from tcf.path.models import CheckpointSession, UnitProgress
from tcf.path.service import (
    checkpoint_ids,
    finish_checkpoint,
    learner_start_level,
    pace,
    path_units,
    unit_pool,
)
from tcf.practice.models import Attempt, SkillRating
from tcf.profile.service import get_profile
from tcf.rating import LEVEL_RATING

DAY = date(2027, 1, 10)


def _note(session: Session, note_id: str, level: str) -> None:
    session.add(GrammarNote(id=note_id, level=level, title=note_id, body_md="-", active=True))


def _unit(session: Session, unit_id: str, level: str, order: int, notes: list[str],
          theme: str = "travail") -> Unit:
    unit = Unit(id=unit_id, level=level, order=order, title_vi=unit_id,
                grammar_note_ids=notes, theme=theme, active=True)
    session.add(unit)
    return unit


def _question(session: Session, qid: str, section: str, level: str, *, note: str | None = None,
              topic: str = "travail", split: str = "practice") -> str:
    session.add(Question(
        id=qid, section=section, level=level, topic=topic, prompt="?",
        options=["a", "b", "c", "d"], answer=0, explanation_vi="-", grammar_note_id=note,
        difficulty=LEVEL_RATING[level], split=split, exam_form="A" if split == "exam" else None,
        active=True,
    ))
    return qid


def _ratings(session: Session, **ratings: float) -> None:
    for section, value in ratings.items():
        session.add(SkillRating(section=section, topic="", rating=value))


@pytest.fixture()
def course(session: Session) -> None:
    """Two A2 units, two B1 units and one B2 unit."""
    for note_id, level in (("gn-a", "A2"), ("gn-b", "A2"), ("gn-c", "B1"), ("gn-d", "B1"),
                           ("gn-e", "B2")):
        _note(session, note_id, level)
    session.flush()
    _unit(session, "u-a2-1", "A2", 1, ["gn-a"])
    _unit(session, "u-a2-2", "A2", 2, ["gn-b"])
    _unit(session, "u-b1-2", "B1", 2, ["gn-d"])
    _unit(session, "u-b1-1", "B1", 1, ["gn-c"])
    _unit(session, "u-b2-1", "B2", 1, ["gn-e"])
    session.flush()


def _statuses(session: Session) -> dict[str, str]:
    return {v.unit.id: v.status for v in path_units(session)}


@pytest.mark.usefixtures("course")
def test_path_starts_at_weakest_section_level(session: Session) -> None:
    _ratings(session, listening=260, structures=380, reading=330)  # weakest: A2
    session.flush()
    assert learner_start_level(session) == "A2"
    assert _statuses(session) == {"u-a2-1": "current", "u-a2-2": "locked",
                                  "u-b1-1": "locked", "u-b1-2": "locked"}

    session.query(SkillRating).filter_by(section="listening").update({"rating": 350})
    session.flush()
    assert learner_start_level(session) == "B1"
    assert [v.unit.id for v in path_units(session)] == ["u-a2-1", "u-a2-2", "u-b1-1", "u-b1-2"]
    assert _statuses(session) == {"u-a2-1": "skippable", "u-a2-2": "skippable",
                                  "u-b1-1": "current", "u-b1-2": "locked"}


@pytest.mark.usefixtures("course")
def test_target_change_keeps_progress_and_recomputes(session: Session) -> None:
    session.add(UnitProgress(unit_id="u-a2-1", status="passed", started_day=DAY,
                             finished_day=DAY, best_score=0.9))
    session.flush()
    get_profile(session).target_level = "B2"
    assert _statuses(session) == {"u-a2-1": "done", "u-a2-2": "current", "u-b1-1": "locked",
                                  "u-b1-2": "locked", "u-b2-1": "locked"}
    get_profile(session).target_level = "A2"
    assert _statuses(session) == {"u-a2-1": "done", "u-a2-2": "current"}
    session.add(UnitProgress(unit_id="u-a2-2", status="skipped", finished_day=DAY))
    session.flush()
    assert _statuses(session) == {"u-a2-1": "done", "u-a2-2": "done"}


@pytest.mark.usefixtures("course")
def test_current_unit_exists_when_start_is_above_target(session: Session) -> None:
    _ratings(session, listening=460, structures=460, reading=460)  # B2, target B1
    session.flush()
    statuses = _statuses(session)
    # The highest level on the path comes first, not the beginners' units.
    assert statuses["u-b1-1"] == "current"
    assert list(statuses.values()).count("current") == 1


@pytest.mark.usefixtures("course")
def test_pace_without_exam_date(session: Session) -> None:
    p = pace(session, DAY)
    assert (p.units_left, p.weeks_left, p.per_week, p.warning) == (4, None, None, None)


@pytest.mark.usefixtures("course")
def test_pace_after_mock_window_warns(session: Session) -> None:
    profile = get_profile(session)
    for exam_day in (DAY + timedelta(days=20), DAY, DAY - timedelta(days=3)):
        profile.exam_date = exam_day
        p = pace(session, DAY)
        assert p.per_week is None
        assert p.warning == "Đã vào giai đoạn thi thử"


@pytest.mark.usefixtures("course")
def test_pace_warns_above_two_per_week(session: Session) -> None:
    profile = get_profile(session)
    profile.exam_date = DAY + timedelta(days=7 * 6)  # 2 weeks before the mock window
    p = pace(session, DAY)
    assert p.weeks_left == 2 and p.per_week == 2 and p.warning is None
    profile.exam_date = DAY + timedelta(days=7 * 5)  # 1 week
    p = pace(session, DAY)
    assert p.per_week == 4
    assert p.warning is not None and "4" in p.warning
    profile.exam_date = DAY + timedelta(days=7 * 4 + 9)
    p = pace(session, DAY)
    assert p.per_week == 3.1
    assert p.warning is not None and "khoảng 4 unit mỗi tuần" in p.warning


@pytest.mark.usefixtures("course")
def test_unit_pool_by_note_and_theme(session: Session) -> None:
    _question(session, "st-1", "structures", "B1", note="gn-c")
    _question(session, "st-2", "structures", "B2", note="gn-c")
    _question(session, "st-x", "structures", "B1", note="gn-d")
    _question(session, "li-1", "listening", "B1", topic="santé")
    _question(session, "li-2", "listening", "B1", topic="travail")
    _question(session, "li-3", "listening", "A2", topic="travail")
    session.flush()
    unit = session.get(Unit, "u-b1-1")
    assert unit is not None
    assert unit_pool(session, unit, "structures") == ["st-1", "st-2"]
    assert unit_pool(session, unit, "listening") == ["li-2", "li-1"]


@pytest.mark.usefixtures("course")
def test_exam_items_not_in_unit_pool(session: Session) -> None:
    _question(session, "st-p", "structures", "B1", note="gn-c")
    _question(session, "st-e", "structures", "B1", note="gn-c", split="exam")
    _question(session, "li-e", "listening", "B1", split="exam")
    session.flush()
    unit = session.get(Unit, "u-b1-1")
    assert unit is not None
    assert unit_pool(session, unit, "structures") == ["st-p"]
    assert unit_pool(session, unit, "listening") == []
    assert checkpoint_ids(session, unit, DAY) == ["st-p"]


@pytest.mark.usefixtures("course")
def test_checkpoint_prefers_unseen_then_least_recent(session: Session) -> None:
    ids = [_question(session, f"st-{i:02d}", "structures", "B1", note="gn-c") for i in range(12)]
    session.flush()
    # Four seen questions; st-00 longest ago, st-03 most recently.
    for i, qid in enumerate(ids[:4]):
        session.add(Attempt(question_id=qid, chosen=0, correct=True, mode="practice",
                            day=DAY - timedelta(days=10 - i)))
    session.flush()
    unit = session.get(Unit, "u-b1-1")
    assert unit is not None
    chosen = checkpoint_ids(session, unit, DAY)
    assert len(chosen) == 10
    assert set(chosen) == set(ids[4:]) | {"st-00", "st-01"}
    assert checkpoint_ids(session, unit, DAY) == chosen


@pytest.mark.usefixtures("course")
def test_checkpoint_mixes_sections(session: Session) -> None:
    for i in range(8):
        _question(session, f"st-{i}", "structures", "B1", note="gn-c")
        _question(session, f"li-{i}", "listening", "B1")
        _question(session, f"re-{i}", "reading", "B1")
    session.flush()
    unit = session.get(Unit, "u-b1-1")
    assert unit is not None
    chosen = checkpoint_ids(session, unit, DAY)
    sections = [qid[:2] for qid in chosen]
    assert (sections.count("st"), sections.count("li"), sections.count("re")) == (5, 3, 2)


def _answer(session: Session, ids: list[str], right: int, unit: str = "u-a2-1") -> int:
    test = CheckpointSession(unit_id=unit, day=DAY, question_ids=ids)
    session.add(test)
    session.flush()
    for n, qid in enumerate(ids):
        session.add(Attempt(question_id=qid, chosen=0, correct=n < right, mode="checkpoint",
                            day=DAY, session_id=test.id))
    session.flush()
    return test.id


@pytest.mark.usefixtures("course")
def test_checkpoint_pass_marks_passed_or_skipped(session: Session) -> None:
    ids = [_question(session, f"st-{i:02d}", "structures", "A2", note="gn-a") for i in range(10)]
    session.flush()
    sid = _answer(session, ids, right=7)
    result = finish_checkpoint(session, "u-a2-1", ids, DAY, sid)
    assert (result.score, result.passed) == (0.7, False)
    progress = session.get(UnitProgress, "u-a2-1")
    assert progress is not None and progress.status == "learning"

    sid = _answer(session, ids, right=8)
    result = finish_checkpoint(session, "u-a2-1", ids, DAY, sid)
    assert (result.score, result.passed, result.status) == (0.8, True, "passed")
    assert progress.best_score == 0.8 and progress.finished_day == DAY

    # A unit never started and passed straight away is skipped.
    sid = _answer(session, ids, right=10, unit="u-a2-2")
    assert finish_checkpoint(session, "u-a2-2", ids, DAY, sid).status == "skipped"


@pytest.mark.usefixtures("course")
def test_checkpoint_requires_issued_set_and_own_answers(
    client: TestClient, session: Session,
) -> None:
    path = "/api/units/u-a2-1/checkpoint"
    day = {"day": DAY.isoformat()}
    for i in range(10):
        _question(session, f"st-{i}", "structures", "A2", note="gn-a")
    session.flush()
    started = client.post(path + "/start", json=day)
    assert started.status_code == 200
    test = started.json()
    ids = test["question_ids"]
    sid = test["session_id"]
    finish = {**day, "question_ids": ids, "session_id": sid}
    for bad in (ids[:1], ids[:1] * 10, [*ids[1:], "other"]):
        assert client.post(path, json={**finish, "question_ids": bad}).status_code == 422
    for i, qid in enumerate(ids):
        answer = {**day, "mode": "checkpoint", "session_id": sid,
                  "question_id": qid, "chosen": int(i >= 8)}
        assert client.post("/api/attempts", json=answer).status_code == 200
    other = client.post(path + "/start", json=day).json()
    assert client.post(path, json={**finish, "session_id": other["session_id"]}).status_code == 409
    assert client.post(path, json=finish).json()["score"] == 0.8
    assert client.post(path, json=finish).status_code == 409


def test_path_routes(client: TestClient, session: Session) -> None:
    _note(session, "gn-a", "A2")
    session.flush()
    _unit(session, "u-a2-1", "A2", 1, ["gn-a"])
    ids = [_question(session, f"st-{i:02d}", "structures", "A2", note="gn-a") for i in range(10)]
    session.flush()

    body = client.get("/api/path", params={"day": DAY.isoformat()}).json()
    assert body["start_level"] == "A2" and body["target_level"] == "B1"
    assert [(u["id"], u["status"]) for u in body["units"]] == [("u-a2-1", "current")]
    assert body["pace"]["units_left"] == 1

    got = client.get("/api/units/u-a2-1/checkpoint", params={"day": DAY.isoformat()}).json()
    assert sorted(got["question_ids"]) == ids
    started = client.post("/api/units/u-a2-1/checkpoint/start", json={"day": DAY.isoformat()})
    sid = started.json()["session_id"]
    for qid in ids:
        client.post("/api/attempts", json={"question_id": qid, "chosen": 0, "mode": "checkpoint",
                                           "day": DAY.isoformat(), "session_id": sid})
    result = client.post("/api/units/u-a2-1/checkpoint",
                         json={"question_ids": ids, "day": DAY.isoformat(),
                               "session_id": sid}).json()
    assert result == {"score": 1.0, "passed": True, "status": "skipped"}
    assert client.get("/api/units/nope/checkpoint",
                      params={"day": DAY.isoformat()}).status_code == 404

    assert client.post("/api/lessons/gn-a/done", json={"day": DAY.isoformat()}).status_code == 200
    assert client.post("/api/lessons/nope/done", json={"day": DAY.isoformat()}).status_code == 404
    ok = client.post("/api/external-listening",
                     json={"day": DAY.isoformat(), "minutes": 15, "source": "RFI"})
    assert ok.status_code == 200
    bad = client.post("/api/external-listening",
                      json={"day": DAY.isoformat(), "minutes": 0, "source": "RFI"})
    assert bad.status_code == 422


def test_lesson_starts_the_current_unit(client: TestClient, session: Session) -> None:
    _note(session, "gn-a", "A2")
    session.flush()
    _unit(session, "u-a2-1", "A2", 1, ["gn-a"])
    session.flush()
    client.post("/api/lessons/gn-a/done", json={"day": DAY.isoformat()})
    progress = session.get(UnitProgress, "u-a2-1")
    assert progress is not None and (progress.status, progress.started_day) == ("learning", DAY)


@pytest.mark.usefixtures("course")
def test_path_does_not_regress_on_elo_fluctuation(session: Session) -> None:
    # Once B1 is in progress, a dip in Elo back to A2 must not re-lock B1.
    _ratings(session, listening=260, structures=260, reading=260)
    session.add(UnitProgress(unit_id="u-b1-1", status="learning", started_day=DAY))
    session.flush()
    assert _statuses(session) == {
        "u-a2-1": "skippable", "u-a2-2": "skippable", "u-b1-1": "current", "u-b1-2": "locked",
    }


@pytest.mark.usefixtures("course")
def test_path_keeps_in_progress_unit_when_elo_rises(session: Session) -> None:
    _ratings(session, listening=350, structures=350, reading=350)
    session.add(UnitProgress(unit_id="u-a2-1", status="learning", started_day=DAY))
    session.flush()
    assert _statuses(session)["u-a2-1"] == "current"


@pytest.mark.usefixtures("course")
def test_pace_follows_minutes_a_day(session: Session) -> None:
    profile = get_profile(session)
    profile.exam_date = DAY + timedelta(days=7 * 6)  # needs 2 units a week
    profile.daily_minutes = 30
    slow = pace(session, DAY)
    assert slow.weeks_needed == 4
    assert slow.warning is not None and "30 phút" in slow.warning
    profile.daily_minutes = 60
    assert (pace(session, DAY).weeks_needed, pace(session, DAY).warning) == (2, None)
    profile.daily_minutes = 120
    assert pace(session, DAY).weeks_needed == 1

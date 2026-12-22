import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.practice.models import Attempt
from tcf.vocab.models import VocabCard
from tests.helpers import DAY, seed_fixture_content


@pytest.fixture(autouse=True)
def _content(session: Session) -> None:
    seed_fixture_content(session)


def _make_progress(client: TestClient) -> None:
    client.put("/api/profile", json={"target_level": "B2", "exam_date": "2027-06-01",
                                     "daily_minutes": 45, "ignore_punct": True,
                                     "ignore_accents": False})
    client.post("/api/attempts", json={"question_id": "st-b1-0001", "chosen": 1,
                                       "mode": "practice", "day": DAY})
    client.post("/api/vocab/personal", json={"fr": "la flânerie", "vi": "dạo chơi"})
    client.post("/api/dictations/di-a2-0001/sentences/0/check", json={"typed": "le", "day": DAY})
    client.get("/api/today", params={"day": DAY})


def test_export_shape(client: TestClient) -> None:
    _make_progress(client)
    response = client.get("/api/backup")
    assert response.status_code == 200
    assert "tcf-backup-" in response.headers["content-disposition"]
    data = response.json()
    assert data["version"] == 1
    assert data["profile"]["target_level"] == "B2"
    assert len(data["attempts"]) == 1
    assert data["personal_vocab"][0]["fr"] == "la flânerie"
    assert len(data["study_days"]) == 1


def test_question_progress_roundtrip_and_old_backups(client: TestClient, session: Session) -> None:
    from tcf.content.models import Question, QuestionFlag
    from tcf.path.models import CheckpointSession

    q = session.get(Question, "st-b1-0001")
    assert q is not None
    q.difficulty = 312.5
    q.flagged = True
    session.add(QuestionFlag(question_id=q.id, reason="incorrect", day=DAY))
    session.flush()
    saved = client.get("/api/backup").json()
    q.difficulty = 350
    q.flagged = False
    session.query(QuestionFlag).delete()
    session.add(CheckpointSession(unit_id="unit", question_ids=[q.id], day=DAY))
    session.flush()
    assert client.post("/api/backup", json=saved).status_code == 200
    session.refresh(q)
    assert (q.difficulty, q.flagged) == (312.5, True)
    assert session.query(QuestionFlag).one().reason == "incorrect"
    assert session.query(CheckpointSession).count() == 0
    saved.pop("question_state")
    saved.pop("question_flags")
    assert client.post("/api/backup", json=saved).status_code == 200
    session.refresh(q)
    assert (q.difficulty, q.flagged) == (312.5, True)
    assert session.query(QuestionFlag).one().reason == "incorrect"


def test_roundtrip_restores_state(client: TestClient, session: Session) -> None:
    _make_progress(client)
    backup = client.get("/api/backup").json()

    client.put("/api/profile", json={"target_level": "A2", "exam_date": None,
                                     "daily_minutes": 30, "ignore_punct": True,
                                     "ignore_accents": False})
    client.post("/api/attempts", json={"question_id": "st-a2-0001", "chosen": 0,
                                       "mode": "practice", "day": DAY})

    response = client.post("/api/backup", json=backup)
    assert response.status_code == 200, response.text
    assert client.get("/api/profile").json()["target_level"] == "B2"
    assert session.query(Attempt).count() == 1
    assert session.query(VocabCard).count() == len(backup["vocab_cards"])
    assert client.get("/api/backup").json()["personal_vocab"] == backup["personal_vocab"]


def test_restore_ignores_unreferenced_retired_question_state(client: TestClient) -> None:
    backup = client.get("/api/backup").json()
    backup["question_state"]["retired"] = {"difficulty": 250, "flagged": False}
    assert client.post("/api/backup", json=backup).status_code == 200
    backup["question_flags"] = [{"question_id": "retired", "reason": "error", "day": DAY}]
    assert client.post("/api/backup", json=backup).status_code == 422


def test_invalid_exam_result_rejected_before_restore(client: TestClient, session: Session) -> None:
    _make_progress(client)
    backup = client.get("/api/backup").json()
    backup["attempts"] = []
    backup["exam_sessions"] = [{
        "day": DAY, "form": "A", "started_at": backup["exported_at"],
        "finished_at": backup["exported_at"], "sections": [],
        "result": {"session_id": 1, "form": "A", "sections": [{"score": 400}]},
    }]
    assert client.post("/api/backup", json=backup).status_code == 422
    assert session.query(Attempt).count() == 1


def test_wrong_version_rejected_state_kept(client: TestClient, session: Session) -> None:
    """Review Focus 5."""
    _make_progress(client)
    backup = client.get("/api/backup").json()
    backup["version"] = 2
    assert client.post("/api/backup", json=backup).status_code == 422
    assert session.query(Attempt).count() == 1


def test_malformed_rejected_state_kept(client: TestClient, session: Session) -> None:
    _make_progress(client)
    assert client.post("/api/backup", json={"version": 1, "attempts": "nope"}).status_code == 422
    assert session.query(Attempt).count() == 1
    assert client.get("/api/profile").json()["target_level"] == "B2"


def test_unknown_question_id_rejected(client: TestClient, session: Session) -> None:
    _make_progress(client)
    backup = client.get("/api/backup").json()
    backup["attempts"][0]["question_id"] = "does-not-exist"
    response = client.post("/api/backup", json=backup)
    assert response.status_code == 422
    assert "does-not-exist" in response.text
    assert session.query(Attempt).count() == 1


def test_roundtrip_keeps_path_progress(client: TestClient, session: Session) -> None:
    from tcf.path.models import ExternalListening, LessonView, UnitProgress

    session.add(UnitProgress(unit_id="u-x", status="passed", started_day=None,
                             finished_day=None, best_score=0.9))
    session.add(LessonView(note_id="gn-subjonctif", day="2027-01-10"))
    session.add(ExternalListening(day="2027-01-10", minutes=20, source="RFI"))
    session.flush()
    backup = client.get("/api/backup").json()
    assert backup["unit_progress"][0]["status"] == "passed"
    session.query(UnitProgress).delete()
    session.query(LessonView).delete()
    session.flush()
    assert client.post("/api/backup", json=backup).status_code == 200
    assert session.query(UnitProgress).count() == 1
    assert session.query(LessonView).count() == 1
    assert session.query(ExternalListening).count() == 1
    # Backups made before the path existed still restore.
    for key in ("unit_progress", "lesson_views", "external_listening"):
        del backup[key]
    assert client.post("/api/backup", json=backup).status_code == 200
    assert session.query(UnitProgress).count() == 0


def test_roundtrip_keeps_mock_exams(client: TestClient, session: Session) -> None:
    from datetime import UTC, date, datetime

    from tcf.exam.models import ExamRelease, ExamSession

    session.add(ExamRelease(form="A", released_day=date(2027, 5, 1)))
    session.add(ExamSession(form="A", day=date(2027, 5, 1), started_at=datetime.now(UTC),
                            finished_at=datetime.now(UTC), attempt_floor=0, sections=[],
                            result={"session_id": 1, "form": "A", "sections": []}))
    session.flush()
    backup = client.get("/api/backup").json()
    assert backup["exam_releases"] == [{"form": "A", "released_day": "2027-05-01"}]
    session.query(ExamSession).delete()
    session.query(ExamRelease).delete()
    session.flush()
    assert client.post("/api/backup", json=backup).status_code == 200
    assert session.get(ExamRelease, "A") is not None
    restored = session.query(ExamSession).one()
    assert restored.result is not None and restored.finished_at is not None
    assert restored.result["session_id"] == restored.id


@pytest.mark.parametrize("mode", ["checkpoint", "exam"])
def test_backup_keeps_checkpoint_and_exam_answers(client: TestClient, session: Session,
                                                  mode: str) -> None:
    # Historical answers have no session reference in v1 backups.
    session.add(Attempt(question_id="st-b1-0001", chosen=1, correct=True, mode=mode, day=DAY))
    session.flush()
    response = client.get("/api/backup")
    assert response.status_code == 200, response.text
    backup = response.json()
    assert [a["mode"] for a in backup["attempts"]] == [mode]
    session.query(Attempt).delete()
    session.flush()
    assert client.post("/api/backup", json=backup).status_code == 200
    assert session.query(Attempt).one().mode == mode


def test_backup_preserves_personal_pos_and_gender(client: TestClient, session: Session) -> None:
    from tcf.content.models import VocabEntry

    session.add(VocabEntry(
        id="pv-meta", fr="la flânerie", vi="sự dạo chơi", pos="noun", gender="f",
        level="B2", theme="personnel", source="personal", active=True,
    ))
    session.flush()
    backup = client.get("/api/backup").json()
    assert backup["personal_vocab"][0]["pos"] == "noun"
    assert backup["personal_vocab"][0]["gender"] == "f"
    assert client.post("/api/backup", json=backup).status_code == 200
    restored = session.get(VocabEntry, "pv-meta")
    assert restored is not None and restored.pos == "noun" and restored.gender == "f"

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.config import Settings, get_settings
from tcf.content.models import Question
from tcf.practice.models import SkillRating
from tests.helpers import DAY, seed_fixture_content


@pytest.fixture(autouse=True)
def _content(session: Session) -> None:
    seed_fixture_content(session)


def _attempt(client: TestClient, qid: str, chosen: int, mode: str = "practice") -> dict:
    response = client.post(
        "/api/attempts", json={"question_id": qid, "chosen": chosen, "mode": mode, "day": DAY}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_question_hides_answer(client: TestClient) -> None:
    body = client.get("/api/questions/li-b1-0001").json()
    assert body["prompt"] == "Quand l'homme va-t-il envoyer le rapport ?"
    assert len(body["options"]) == 4
    for hidden in ("answer", "explanation_vi", "script"):
        assert hidden not in body


def test_reading_question_includes_passage(client: TestClient) -> None:
    body = client.get("/api/questions/re-a2-0001-q1").json()
    assert body["passage"]["title"] == "Avis aux habitants"


def test_correct_attempt_raises_section_rating(client: TestClient, session: Session) -> None:
    result = _attempt(client, "st-b1-0001", 1)
    assert result["correct"] is True
    assert result["answer"] == 1
    assert result["section_rating"] > 250
    assert result["grammar_note_id"] == "gn-subjonctif"
    question = session.get(Question, "st-b1-0001")
    assert question is not None and question.difficulty < 350
    topic = session.get(SkillRating, ("structures", "subjonctif"))
    assert topic is not None and topic.rating > 250


def test_wrong_attempt_lowers_rating(client: TestClient) -> None:
    result = _attempt(client, "st-b1-0001", 0)
    assert result["correct"] is False
    assert result["section_rating"] < 250


def test_placement_attempt_leaves_difficulty(client: TestClient, session: Session) -> None:
    practice_gain = _attempt(client, "st-a2-0001", 1)["section_rating"] - 250
    session.query(SkillRating).delete()
    question = session.get(Question, "st-a2-0001")
    assert question is not None
    question.difficulty = 250
    session.flush()

    placement = _attempt(client, "st-a2-0001", 1, mode="placement")
    assert placement["section_rating"] - 250 > practice_gain
    session.refresh(question)
    assert question.difficulty == 250


def test_listening_result_includes_transcript(client: TestClient) -> None:
    result = _attempt(client, "li-b1-0001", 1)
    assert result["transcript"][1]["text"].startswith("Pas encore")


def test_audio_url_null_when_file_missing(client: TestClient, session: Session) -> None:
    question = session.get(Question, "li-b1-0001")
    assert question is not None
    question.audio_key = "abc123"
    session.flush()
    assert client.get("/api/questions/li-b1-0001").json()["audio_url"] is None


def test_audio_url_when_file_exists(client: TestClient, session: Session, tmp_path: Path) -> None:
    (tmp_path / "abc123.wav").write_bytes(b"RIFF")
    client.app.dependency_overrides[get_settings] = lambda: Settings(audio_dir=tmp_path)  # type: ignore[attr-defined]
    question = session.get(Question, "li-b1-0001")
    assert question is not None
    question.audio_key = "abc123"
    session.flush()
    assert client.get("/api/questions/li-b1-0001").json()["audio_url"] == "/audio/abc123.wav"


def test_inactive_question_404(client: TestClient, session: Session) -> None:
    question = session.get(Question, "st-a2-0001")
    assert question is not None
    question.active = False
    session.flush()
    assert client.get("/api/questions/st-a2-0001").status_code == 404
    response = client.post(
        "/api/attempts",
        json={"question_id": "st-a2-0001", "chosen": 1, "mode": "practice", "day": DAY},
    )
    assert response.status_code == 404


def test_chosen_out_of_range_422(client: TestClient) -> None:
    response = client.post(
        "/api/attempts",
        json={"question_id": "st-a2-0001", "chosen": 4, "mode": "practice", "day": DAY},
    )
    assert response.status_code == 422


def test_grammar_note_and_passage(client: TestClient) -> None:
    note = client.get("/api/grammar-notes/gn-subjonctif").json()
    assert note["title"] == "Le subjonctif présent"
    passage = client.get("/api/passages/re-a2-0001").json()
    assert passage["question_ids"] == ["re-a2-0001-q1", "re-a2-0001-q2"]


def test_coverage_counts(client: TestClient) -> None:
    coverage = client.get("/api/content/coverage").json()
    assert coverage["structures"] == {"A2": 1, "B1": 1}
    assert coverage["reading"] == {"A2": 2}
    assert coverage["dictation"] == {"A2": 2}
    assert coverage["vocab"] == {"A2": 1, "B1": 2}


def test_stats_summary(client: TestClient) -> None:
    _attempt(client, "st-b1-0001", 1)
    _attempt(client, "st-a2-0001", 0)
    stats = client.get("/api/stats/summary", params={"day": DAY}).json()
    assert stats["structures"]["attempts_14d"] == 2
    assert stats["structures"]["accuracy_14d"] == 0.5
    assert stats["listening"]["accuracy_14d"] is None
    assert stats["listening"]["level"] == "A2"


def test_result_quotes_the_evidence_sentence(client: TestClient, session: Session) -> None:
    question = session.get(Question, "li-b1-0001")
    assert question is not None
    question.evidence = "Pas encore"
    session.flush()
    assert _attempt(client, "li-b1-0001", 1)["evidence"] == "Pas encore"


def test_passage_names_its_source(client: TestClient, session: Session) -> None:
    """Adapted texts carry the credit their licence asks for; original ones carry none."""
    from tcf.content.models import Passage

    passage = session.get(Passage, "re-a2-0001")
    assert passage is not None
    assert client.get("/api/passages/re-a2-0001").json()["source"] is None
    passage.source_info = {"name": "Wikinews", "url": "https://fr.wikinews.org/w/index.php?oldid=1",
                           "licence": "CC-BY-SA-4.0", "author": "Contributeurs de Wikinews",
                           "retrieved": "2026-12-20"}
    session.flush()
    assert client.get("/api/passages/re-a2-0001").json()["source"] == {
        "name": "Wikinews", "url": "https://fr.wikinews.org/w/index.php?oldid=1",
        "licence": "CC-BY-SA-4.0", "author": "Contributeurs de Wikinews"}

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.content.models import VocabEntry
from tcf.vocab import srs
from tcf.vocab.models import VocabCard, VocabReview
from tests.helpers import DAY, seed_fixture_content

NOW = datetime(2027, 1, 10, 8, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _content(session: Session) -> None:
    seed_fixture_content(session)


def _card(session: Session, entry_id: str, due: datetime) -> None:
    card = srs.new_card(due)
    session.add(VocabCard(entry_id=entry_id, card=card, due=due))
    session.flush()


def test_again_due_before_good() -> None:
    card = srs.new_card(NOW)
    again = srs.due_of(srs.review(card, 1, NOW))
    good = srs.due_of(srs.review(card, 3, NOW))
    assert NOW <= again < good


def test_review_queue_only_due(client: TestClient, session: Session) -> None:
    past = datetime.now(UTC) - timedelta(hours=1)
    _card(session, "vo-b1-travail-0001", past)
    _card(session, "vo-a2-logement-0001", datetime.now(UTC) + timedelta(days=3))
    queue = client.get("/api/vocab/review").json()
    assert [c["entry"]["id"] for c in queue] == ["vo-b1-travail-0001"]
    assert queue[0]["entry"]["vi"] == "kỳ nghỉ phép"


def test_post_review_moves_due_and_logs(client: TestClient, session: Session) -> None:
    _card(session, "vo-b1-travail-0001", datetime.now(UTC) - timedelta(hours=1))
    response = client.post(
        "/api/vocab/review", json={"entry_id": "vo-b1-travail-0001", "rating": 3, "day": DAY}
    )
    assert response.status_code == 200
    card = session.get(VocabCard, "vo-b1-travail-0001")
    assert card is not None and card.due > datetime.now(UTC)
    assert session.query(VocabReview).count() == 1


def test_review_without_card_404(client: TestClient) -> None:
    response = client.post(
        "/api/vocab/review", json={"entry_id": "vo-b1-travail-0001", "rating": 3, "day": DAY}
    )
    assert response.status_code == 404


def test_learn_skips_existing_cards(client: TestClient, session: Session) -> None:
    _card(session, "vo-b1-travail-0001", NOW)
    learned = client.post("/api/vocab/learn", json={"count": 10, "day": DAY}).json()
    ids = [e["id"] for e in learned]
    assert sorted(ids) == ["vo-a2-logement-0001", "vo-b1-voyage-0001"]
    assert session.query(VocabCard).count() == 3


def test_learn_prefers_learner_level(client: TestClient) -> None:
    learned = client.post("/api/vocab/learn", json={"count": 1, "day": DAY}).json()
    assert learned[0]["level"] == "A2"  # learner starts at A2


def test_lookup_ignores_article_and_case(client: TestClient) -> None:
    found = client.get("/api/vocab/lookup", params={"word": "Congé"}).json()
    assert [e["id"] for e in found] == ["vo-b1-travail-0001"]
    assert client.get("/api/vocab/lookup", params={"word": "inconnu"}).json() == []


def test_lookup_handles_leading_elision(client: TestClient) -> None:
    found = client.get("/api/vocab/lookup", params={"word": "d'congé"}).json()
    assert [e["id"] for e in found] == ["vo-b1-travail-0001"]


def test_entries_filter(client: TestClient) -> None:
    body = client.get("/api/vocab/entries", params={"level": "B1"}).json()
    assert body["total"] == 2
    body = client.get("/api/vocab/entries", params={"q": "loyer"}).json()
    assert [e["id"] for e in body["items"]] == ["vo-a2-logement-0001"]


def test_entries_page_break_is_stable_for_identical_words(
    client: TestClient, session: Session,
) -> None:
    ids = [f"pv-{i:02d}" for i in range(51)]
    for entry_id in reversed(ids):
        session.add(VocabEntry(id=entry_id, fr="livre", vi="sách", pos="noun", level="A2",
                               theme="t", source="personal", active=True))
    session.flush()
    for page, expected in [(1, ids[:50]), (2, ids[50:])]:
        body = client.get("/api/vocab/entries", params={"source": "personal", "page": page}).json()
        assert body["total"] == 51
        assert [e["id"] for e in body["items"]] == expected


def test_entries_rejects_page_zero(client: TestClient) -> None:
    assert client.get("/api/vocab/entries?page=0").status_code == 422


def test_personal_word_crud(client: TestClient, session: Session) -> None:
    created = client.post("/api/vocab/personal", json={"fr": "la flânerie", "vi": ""}).json()
    entry_id = created["id"]
    assert entry_id.startswith("pv-")
    assert session.get(VocabCard, entry_id) is not None

    patched = client.patch(f"/api/vocab/personal/{entry_id}", json={"vi": "sự dạo chơi"}).json()
    assert patched["vi"] == "sự dạo chơi"
    listed = client.get("/api/vocab/entries", params={"source": "personal"}).json()
    assert listed["total"] == 1

    assert client.delete(f"/api/vocab/personal/{entry_id}").status_code == 204
    assert session.get(VocabEntry, entry_id) is None


def test_cannot_patch_content_entry_404(client: TestClient) -> None:
    response = client.patch("/api/vocab/personal/vo-b1-travail-0001", json={"vi": "x"})
    assert response.status_code == 404


def test_lookup_lemmatized_and_ipa_on_entry(session: Session, tmp_path: Path) -> None:
    from collections.abc import Iterator

    from tcf.config import Settings
    from tcf.db import get_session
    from tcf.main import create_app

    (tmp_path / "lexicon.tsv").write_text(
        "form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n"
        "congés\tcongé\tB1\t20\tkɔ̃ʒe\tNOM\tm\t\n"
        "congé\tcongé\tB1\t20\tkɔ̃ʒe\tNOM\tm\t\n",
        encoding="utf-8",
    )
    app = create_app(
        Settings(data_dir=tmp_path, voices_dir=tmp_path / "voices", audio_dir=tmp_path / "audio")
    )

    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        found = c.get("/api/vocab/lookup", params={"word": "congés"}).json()
        assert [e["id"] for e in found] == ["vo-b1-travail-0001"]
        assert found[0]["ipa"] == "kɔ̃ʒe"

        created = c.post("/api/vocab/personal", json={"fr": "le congé", "vi": "nghỉ"}).json()
        res = c.post(f"/api/vocab/personal/{created['id']}/audio")
        assert res.status_code == 503

        from tcf.audio.builder import VOCAB_VOICE, audio_key

        audio_dir = tmp_path / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        (audio_dir / f"{audio_key(VOCAB_VOICE, 'le congé')}.wav").write_bytes(b"RIFF")
        cached = c.post(f"/api/vocab/personal/{created['id']}/audio")
        assert cached.status_code == 200
        assert cached.json()["audio_url"] is not None

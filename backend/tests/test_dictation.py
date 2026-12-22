from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.dictation.models import DictationAttempt
from tcf.dictation.scoring import score_sentence
from tcf.text import normalize_word
from tcf.vocab.models import VocabCard
from tests.helpers import DAY, seed_fixture_content

E = "Je voudrais réserver une table pour deux personnes ce soir."


def _statuses(expected: str, typed: str, punct: bool = True, accents: bool = False) -> list[str]:
    return [t.status for t in score_sentence(expected, typed, punct, accents).tokens]


# --- scoring -----------------------------------------------------------------

def test_wrong_and_missing() -> None:
    s = score_sentence(E, "je voudrais reserver une table pour personnes ce soir", True, False)
    assert s.accuracy == 0.8
    statuses = [t.status for t in s.tokens]
    assert statuses.count("wrong") == 1
    assert statuses.count("missing") == 1
    wrong = next(t for t in s.tokens if t.status == "wrong")
    assert (wrong.expected, wrong.typed) == ("réserver", "reserver")


def test_ignore_accents() -> None:
    typed = "je voudrais reserver une table pour deux personnes ce soir"
    assert score_sentence(E, typed, True, True).accuracy == 1.0


def test_ignore_accents_handles_ligatures() -> None:
    assert score_sentence("Mon cœur bat fort.", "mon coeur bat fort", True, True).accuracy == 1.0
    assert score_sentence("Il mange des œufs.", "il mange des oeufs", True, True).accuracy == 1.0


def test_curly_apostrophe() -> None:
    s = score_sentence("L’homme n’est pas là.", "l'homme n'est pas la", True, False)
    assert s.accuracy == 0.75


def test_decomposed_accents() -> None:
    assert score_sentence("réserver", "re\u0301server", True, False).accuracy == 1.0


def test_guillemets_and_spaces() -> None:
    assert score_sentence("«  Bonjour  », dit-il.", "bonjour   dit-il", True, False).accuracy == 1.0


def test_extra_word() -> None:
    s = score_sentence("je voudrais", "je je voudrais", True, False)
    assert s.accuracy == round(2 / 3, 4)
    assert [t.status for t in s.tokens].count("extra") == 1


def test_punct_counted_when_not_ignored() -> None:
    assert score_sentence("Oui.", "oui", False, False).accuracy == 0.5


def test_tokens_keep_original_spelling() -> None:
    s = score_sentence("Bonjour Paul", "bonjour paul", True, False)
    assert [t.expected for t in s.tokens] == ["Bonjour", "Paul"]
    assert [t.status for t in s.tokens] == ["correct", "correct"]


def test_empty_typed_all_missing() -> None:
    assert _statuses("Il pleut.", "") == ["missing", "missing"]


def test_normalize_word() -> None:
    assert normalize_word("  L’Hôtel ") == "l'hôtel"
    assert normalize_word("re\u0301server") == "réserver"


# --- API -----------------------------------------------------------------------

@pytest.fixture()
def seeded(session: Session) -> None:
    seed_fixture_content(session)


def test_dictation_list_and_detail_hide_text(client: TestClient, seeded: None) -> None:
    listing = client.get("/api/dictations").json()
    assert listing == [{"id": "di-a2-0001", "title": "Au marché", "level": "A2",
                        "topic": "quotidien", "sentence_count": 2}]
    detail = client.get("/api/dictations/di-a2-0001").json()
    assert detail["sentence_count"] == 2
    assert detail["audio_urls"] == [None, None]
    assert "sentences" not in detail


def test_check_returns_score_and_expected(client: TestClient, seeded: None) -> None:
    response = client.post(
        "/api/dictations/di-a2-0001/sentences/0/check",
        json={"typed": "le samedi matin je vais au marché", "day": DAY},
    )
    body = response.json()
    assert body["expected"] == "Le samedi matin, je vais au marché."
    assert body["score"]["accuracy"] == 1.0


URL = "/api/dictations/di-a2-0001/sentences/0/check"


@pytest.fixture()
def loyer(session: Session, seeded: None) -> None:
    from tcf.content.models import Dictation

    dictation = session.get(Dictation, "di-a2-0001")
    assert dictation is not None
    dictation.sentences = ["Le loyer est cher.", "Je dois réserver."]
    session.flush()


def _check(client: TestClient, typed: str, reveal: bool = False) -> dict[str, Any]:
    body: dict[str, Any] = client.post(URL, json={"typed": typed, "day": DAY,
                                                  "reveal": reveal}).json()
    return body


@pytest.mark.usefixtures("loyer")
def test_check_hides_expected_until_perfect(client: TestClient) -> None:
    body = _check(client, "le loyé est")
    assert body["perfect"] is False
    assert body["expected"] is None and body["score"] is None
    assert [m["status"] for m in body["marks"]] == ["correct", "wrong", "correct", "missing"]
    assert [m["typed"] for m in body["marks"]] == ["le", "loyé", "est", None]
    assert "loyer" not in str(body) and "cher" not in str(body)


@pytest.mark.usefixtures("loyer")
def test_first_check_is_the_score(client: TestClient, session: Session) -> None:
    _check(client, "le loyé est")
    body = _check(client, "le loyer est cher")
    assert body["perfect"] is True and body["expected"] == "Le loyer est cher."
    assert body["score"]["accuracy"] == 0.5  # the first check, not the corrected one
    attempts = session.scalars(select(DictationAttempt)).all()
    assert len(attempts) == 1
    assert (attempts[0].accuracy, attempts[0].checks, attempts[0].final) == (0.5, 2, True)
    assert attempts[0].typed == "le loyé est"


@pytest.mark.usefixtures("loyer")
def test_reveal_returns_expected_and_finalises(client: TestClient, session: Session) -> None:
    _check(client, "le loyé")
    body = _check(client, "le loyé", reveal=True)
    assert body["expected"] == "Le loyer est cher."
    assert body["score"]["accuracy"] < 1
    attempt = session.scalars(select(DictationAttempt)).one()
    assert attempt.revealed and attempt.final
    # A new try after the end starts a new attempt.
    _check(client, "le loyer")
    assert len(session.scalars(select(DictationAttempt)).all()) == 2


@pytest.mark.usefixtures("loyer")
def test_vocab_added_once_at_end(client: TestClient, session: Session) -> None:
    first = _check(client, "le loyé est cher")
    assert first["added_entry_ids"] == []
    assert session.get(VocabCard, "vo-a2-logement-0001") is None
    last = _check(client, "le loyer est cher")
    assert last["added_entry_ids"] == ["vo-a2-logement-0001"]
    assert session.get(VocabCard, "vo-a2-logement-0001") is not None


def test_check_index_out_of_range_404(client: TestClient, seeded: None) -> None:
    response = client.post(
        "/api/dictations/di-a2-0001/sentences/5/check", json={"typed": "x", "day": DAY}
    )
    assert response.status_code == 404


@pytest.mark.usefixtures("loyer")
def test_hint_gives_first_letters_only(client: TestClient) -> None:
    body = client.get("/api/dictations/di-a2-0001/sentences/0/hint").json()
    assert body == {"hint": "L_ l____ e__ c___."}
    assert client.get("/api/dictations/di-a2-0001/sentences/9/hint").status_code == 404


def test_dictation_credits_its_real_speakers(
    client: TestClient, session: Session, seeded: None
) -> None:
    from tcf.content.models import Dictation

    d = session.get(Dictation, "di-a2-0001")
    assert d is not None
    assert client.get("/api/dictations/di-a2-0001").json()["speakers"] == []
    ref = {"url": "https://tatoeba.org/audio/download/1", "licence": "CC-BY-4.0", "author": "Rx"}
    d.audio_refs = [ref, {**ref, "url": "https://tatoeba.org/audio/download/2"}]
    session.flush()
    assert client.get("/api/dictations/di-a2-0001").json()["speakers"] == [
        {"author": "Rx", "licence": "CC-BY-4.0"}]

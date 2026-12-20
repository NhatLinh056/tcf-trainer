"""Knowledge section: grammar notes in path order, lesson detail, vocabulary themes."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tcf.config import get_settings
from tcf.content.models import GrammarNote, Question, Unit, VocabEntry
from tcf.vocab import srs
from tcf.vocab.models import VocabCard


def _note(session: Session, note_id: str, level: str, category: str = "grammar",
          order: int = 0, examples: list[dict[str, str]] | None = None) -> None:
    session.add(GrammarNote(id=note_id, level=level, title=note_id.upper(), body_md="Corps",
                            category=category, order=order, examples=examples or [],
                            pitfalls_vi="Bẫy", active=True))


def test_list_in_path_order_then_level(client: TestClient, session: Session) -> None:
    _note(session, "gn-b2", "B2")
    _note(session, "gn-b1", "B1")
    _note(session, "gn-a2", "A2")
    _note(session, "gn-free-a2", "A2", order=5)
    _note(session, "tip-1", "B1", category="strategy")
    session.flush()
    session.add_all([
        Unit(id="u2", level="B1", order=1, title_vi="U2", grammar_note_ids=["gn-b1"],
             theme="t", active=True),
        Unit(id="u1", level="A2", order=1, title_vi="U1", grammar_note_ids=["gn-b2", "gn-a2"],
             theme="t", active=True),
    ])
    session.flush()
    client.post("/api/lessons/gn-a2/done", json={"day": "2027-01-10"})
    notes = client.get("/api/grammar-notes").json()
    assert [n["id"] for n in notes] == ["gn-b2", "gn-a2", "gn-b1", "gn-free-a2", "tip-1"]
    first = notes[1]
    assert (first["unit_ids"], first["read"], first["category"]) == (["u1"], True, "grammar")
    assert notes[-1]["category"] == "strategy"


def test_detail_has_examples_audio_and_quick_checks(client: TestClient, session: Session) -> None:
    _note(session, "gn-x", "B1", examples=[{"fr": "Il faut que tu viennes.", "vi": "Bạn phải đến.",
                                            "audio_key": "k1"}, {"fr": "Sans son", "vi": "-"}])
    session.flush()
    session.add_all([
        Question(id=f"gn-x-qc-{i}", section="structures", level="B1", topic="gn-x", prompt="?",
                 options=["a", "b"], answer=0, explanation_vi="-", grammar_note_id="gn-x",
                 format="quick_check", difficulty=350, active=True) for i in (2, 1)
    ] + [Question(id="st-other", section="structures", level="B1", topic="gn-x", prompt="?",
                  options=["a", "b"], answer=0, explanation_vi="-", grammar_note_id="gn-x",
                  difficulty=350, active=True)])
    session.flush()
    audio_dir: Path = get_settings().audio_dir
    audio_dir.mkdir(parents=True, exist_ok=True)
    (audio_dir / "k1.wav").write_bytes(b"RIFF")
    try:
        body = client.get("/api/grammar-notes/gn-x").json()
    finally:
        (audio_dir / "k1.wav").unlink()
    assert body["examples"] == [
        {"fr": "Il faut que tu viennes.", "vi": "Bạn phải đến.", "audio_url": "/audio/k1.wav"},
        {"fr": "Sans son", "vi": "-", "audio_url": None},
    ]
    assert body["quick_check_ids"] == ["gn-x-qc-1", "gn-x-qc-2"]
    assert (body["pitfalls_vi"], body["category"]) == ("Bẫy", "grammar")


def test_vocab_themes_counts(client: TestClient, session: Session) -> None:
    for i, (theme, level) in enumerate([("travail", "B1"), ("travail", "B1"), ("travail", "B1"),
                                        ("logement", "A2")]):
        session.add(VocabEntry(id=f"vo-{i}", fr=f"mot{i}", vi="từ", pos="noun", level=level,
                               theme=theme, source="content", active=True))
    session.add(VocabEntry(id="vo-me", fr="perso", vi="-", level="B1", theme="travail",
                           source="personal", active=True))
    session.flush()
    now = datetime.now(UTC)
    strong = srs.new_card(now) | {"stability": 30.0}
    weak = srs.new_card(now) | {"stability": 3.0}
    session.add_all([VocabCard(entry_id="vo-0", card=strong, due=now + timedelta(days=30)),
                     VocabCard(entry_id="vo-1", card=weak, due=now)])
    session.flush()
    themes = client.get("/api/vocab/themes").json()
    assert themes == [
        {"theme": "logement", "level": "A2", "total": 1, "learned": 0, "known": 0},
        {"theme": "travail", "level": "B1", "total": 3, "learned": 2, "known": 1},
    ]


def test_tips_follow_their_order_across_levels(client: TestClient, session: Session) -> None:
    _note(session, "tip-b1-first", "B1", category="strategy", order=1)
    _note(session, "tip-a2-second", "A2", category="strategy", order=2)
    session.flush()
    notes = client.get("/api/grammar-notes").json()
    assert [n["id"] for n in notes] == ["tip-b1-first", "tip-a2-second"]

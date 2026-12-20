"""Content schema v2: provenance, licences, exam split, richer notes, path units."""

from pathlib import Path
from typing import Any

import pytest
import yaml
from sqlalchemy.orm import Session

from tcf.content.importer import ContentError, import_packs, load_packs
from tcf.content.models import Dictation, GrammarNote, Passage, Question, Unit, VocabEntry

NOTE = {"id": "gn-x", "level": "B1", "title": "Note", "body_md": "Corps."}
SOURCE_NC = {"name": "Tatoeba", "url": "https://tatoeba.org/fr/sentences/show/1",
             "licence": "CC-BY-NC-4.0", "author": "someone", "retrieved": "2026-12-19"}
SOURCE_SA = {**SOURCE_NC, "licence": "CC-BY-SA-4.0"}


def _pack(root: Path, kind: str, items: list[dict[str, Any]], name: str = "p") -> None:
    folder = root / kind
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.yaml").write_text(
        yaml.safe_dump({"kind": kind, "items": items}, allow_unicode=True), encoding="utf-8")


def _dictation(**extra: Any) -> dict[str, Any]:
    return {"id": "di-b1-9001", "level": "B1", "topic": "t", "title": "T", "voice": "f1",
            "sentences": ["Une phrase.", "Deux phrases."], **extra}


def _reading(**extra: Any) -> dict[str, Any]:
    return {"id": "re-b1-9001", "level": "B1", "topic": "logement", "format": "notice",
            "title": "Avis", "text": "La salle sera fermée lundi.",
            "questions": [{"id": "re-b1-9001-q1", "prompt": "Quand ?",
                           "options": ["Lundi", "Mardi", "Jeudi", "Jamais"], "answer": 0,
                           "explanation_vi": "lundi", "evidence": "fermée lundi"}],
            **extra}


def _errors(exc: pytest.ExceptionInfo[ContentError]) -> str:
    return "\n".join(exc.value.errors)


def test_source_licence_nc_rejected_in_public_dir(tmp_path: Path) -> None:
    public, local = tmp_path / "content", tmp_path / "content-local"
    _pack(public, "dictation", [_dictation(source=SOURCE_NC)])
    with pytest.raises(ContentError) as exc:
        load_packs(public)
    assert "di-b1-9001" in _errors(exc) and "CC-BY-NC-4.0" in _errors(exc)

    (public / "dictation" / "p.yaml").unlink()
    _pack(local, "dictation", [_dictation(source=SOURCE_NC)])
    packs = load_packs(public, local_dirs=[local])
    assert [p.path for p in packs] == ["content-local/dictation/p.yaml"]


def test_share_alike_allowed_in_public_dir(tmp_path: Path) -> None:
    _pack(tmp_path, "dictation", [_dictation(source=SOURCE_SA)])
    assert load_packs(tmp_path)[0].items[0].source.licence == "CC-BY-SA-4.0"


def test_exam_requires_form(tmp_path: Path) -> None:
    _pack(tmp_path, "reading", [_reading(split="exam")])
    with pytest.raises(ContentError) as exc:
        load_packs(tmp_path)
    assert "exam_form" in _errors(exc)


def test_dictation_audio_length_must_match(tmp_path: Path) -> None:
    ref = {"url": "https://tatoeba.org/audio/download/1", "licence": "CC-BY-SA-4.0",
           "author": "x"}
    _pack(tmp_path, "dictation", [_dictation(audio=[ref])])
    with pytest.raises(ContentError) as exc:
        load_packs(tmp_path)
    assert "audio" in _errors(exc)


def test_quick_check_imported_as_structures_question(tmp_path: Path, session: Session) -> None:
    note = {**NOTE, "examples": [{"fr": "Il faut que tu viennes.", "vi": "Bạn phải đến."}],
            "pitfalls_vi": "Đừng dùng indicatif.",
            "quick_check": [{"id": "gn-x-qc1", "prompt": "Il faut que tu ___.",
                             "options": ["viennes", "viens", "viendras", "venais"],
                             "answer": 0, "explanation_vi": "subjonctif"}]}
    _pack(tmp_path, "grammar_notes", [note])
    import_packs(session, load_packs(tmp_path))
    q = session.get(Question, "gn-x-qc1")
    assert q is not None
    assert (q.section, q.grammar_note_id, q.topic, q.format) == (
        "structures", "gn-x", "gn-x", "quick_check")
    stored = session.get(GrammarNote, "gn-x")
    assert stored is not None and stored.examples[0]["fr"] == "Il faut que tu viennes."
    assert stored.pitfalls_vi == "Đừng dùng indicatif." and stored.category == "grammar"


def test_unit_unknown_note_rejected(tmp_path: Path) -> None:
    _pack(tmp_path, "grammar_notes", [NOTE])
    unit = {"id": "u-b1-01", "level": "B1", "order": 1, "title_vi": "Bài 1",
            "grammar_note_ids": ["gn-x", "gn-missing"], "theme": "logement"}
    _pack(tmp_path, "path", [unit])
    with pytest.raises(ContentError) as exc:
        load_packs(tmp_path)
    assert "gn-missing" in _errors(exc)


def test_unit_imported(tmp_path: Path, session: Session) -> None:
    _pack(tmp_path, "grammar_notes", [NOTE])
    unit = {"id": "u-b1-01", "level": "B1", "order": 1, "title_vi": "Bài 1",
            "grammar_note_ids": ["gn-x"], "theme": "logement"}
    _pack(tmp_path, "path", [unit])
    import_packs(session, load_packs(tmp_path))
    stored = session.get(Unit, "u-b1-01")
    assert stored is not None and stored.grammar_note_ids == ["gn-x"] and stored.active


def test_duplicate_id_across_roots(tmp_path: Path) -> None:
    public, local = tmp_path / "content", tmp_path / "content-local"
    _pack(public, "dictation", [_dictation()])
    _pack(local, "dictation", [_dictation()])
    with pytest.raises(ContentError) as exc:
        load_packs(public, local_dirs=[local])
    assert "duplicate id" in _errors(exc)


def test_new_columns_round_trip(tmp_path: Path, session: Session) -> None:
    ref = {"url": "https://tatoeba.org/audio/download/1", "licence": "CC-BY-SA-4.0",
           "author": "x"}
    _pack(tmp_path, "reading", [_reading(split="exam", exam_form="A", source=SOURCE_SA,
                                         level_source="auto")])
    _pack(tmp_path, "dictation", [_dictation(source=SOURCE_SA, audio=[ref, ref])])
    import_packs(session, load_packs(tmp_path))
    q = session.get(Question, "re-b1-9001-q1")
    p = session.get(Passage, "re-b1-9001")
    d = session.get(Dictation, "di-b1-9001")
    assert q is not None and p is not None and d is not None
    assert (q.split, q.exam_form, q.evidence, q.flagged) == ("exam", "A", "fermée lundi", False)
    assert (p.split, p.exam_form, p.source_info["licence"]) == ("exam", "A", "CC-BY-SA-4.0")
    assert d.audio_refs is not None and d.audio_refs[1]["author"] == "x"
    assert d.split == "practice"


LL_REF = {"url": "https://upload.wikimedia.org/x/LL-Q150_(fra)-A-pain.wav.mp3",
          "licence": "CC-BY-SA-4.0", "author": "Speaker A"}


def _vocab(**extra: Any) -> dict[str, Any]:
    return {"id": "vo-a2-x-9001", "fr": "le pain", "vi": "bánh mì", "pos": "noun",
            "gender": "m", "level": "A2", "theme": "alimentation", **extra}


def test_vocab_audio_round_trip(tmp_path: Path, session: Session) -> None:
    _pack(tmp_path, "vocab", [_vocab(audio=LL_REF)])
    import_packs(session, load_packs(tmp_path))
    entry = session.get(VocabEntry, "vo-a2-x-9001")
    assert entry is not None and entry.audio_ref == LL_REF


def test_audio_licence_nc_rejected_in_public_dir(tmp_path: Path) -> None:
    """A recording's own licence must be public too, for words and for dictations."""
    nc = {**LL_REF, "licence": "CC-BY-NC-4.0"}
    _pack(tmp_path, "vocab", [_vocab(audio=nc)])
    _pack(tmp_path, "dictation", [_dictation(audio=[LL_REF, nc])])
    with pytest.raises(ContentError) as exc:
        load_packs(tmp_path)
    errors = _errors(exc)
    assert "vo-a2-x-9001" in errors and "di-b1-9001" in errors
    assert "CC-BY-NC-4.0" in errors

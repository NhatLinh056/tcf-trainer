import shutil
from datetime import date
from pathlib import Path

import pytest
import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from tcf.content.importer import ContentError, import_packs, load_packs
from tcf.content.models import Dictation, GrammarNote, Passage, Question, VocabEntry
from tcf.practice.models import Attempt

FIXTURES = Path(__file__).parent / "fixtures" / "content"


@pytest.fixture()
def content_dir(tmp_path: Path) -> Path:
    target = tmp_path / "content"
    shutil.copytree(FIXTURES, target)
    return target


def _edit(path: Path, change: object) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(data)  # type: ignore[operator]
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def _count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_load_valid_fixture_packs(content_dir: Path) -> None:
    packs = load_packs(content_dir)
    counts = {p.kind: len(p.items) for p in packs}
    assert counts == {
        "vocab": 3, "grammar_notes": 1, "structures": 2,
        "listening": 1, "reading": 1, "dictation": 1,
    }


def test_duplicate_id_reported_with_both_files(content_dir: Path) -> None:
    extra = content_dir / "structures" / "extra.yaml"
    shutil.copy(content_dir / "structures" / "sample.yaml", extra)
    with pytest.raises(ContentError) as exc:
        load_packs(content_dir)
    message = "\n".join(exc.value.errors)
    assert "st-b1-0001" in message
    assert "structures/sample.yaml" in message
    assert "structures/extra.yaml" in message


def test_answer_out_of_range_reported(content_dir: Path) -> None:
    path = content_dir / "structures" / "sample.yaml"
    _edit(path, lambda d: d["items"][0].__setitem__("answer", 4))
    with pytest.raises(ContentError) as exc:
        load_packs(content_dir)
    assert any("st-b1-0001" in e and "answer" in e for e in exc.value.errors)


def test_duplicate_options_reported(content_dir: Path) -> None:
    path = content_dir / "structures" / "sample.yaml"
    _edit(path, lambda d: d["items"][0].__setitem__("options", ["a", "a", "b", "c"]))
    with pytest.raises(ContentError) as exc:
        load_packs(content_dir)
    assert any("st-b1-0001" in e and "distinct" in e for e in exc.value.errors)


def test_unknown_grammar_note_reported(content_dir: Path) -> None:
    path = content_dir / "structures" / "sample.yaml"
    _edit(path, lambda d: d["items"][0].__setitem__("grammar_note", "gn-missing"))
    with pytest.raises(ContentError) as exc:
        load_packs(content_dir)
    assert any("gn-missing" in e for e in exc.value.errors)


def test_import_creates_rows(session: Session, content_dir: Path) -> None:
    report = import_packs(session, load_packs(content_dir))
    assert report.created == 3 + 1 + 2 + 1 + 1 + 2 + 1  # passage and its 2 questions
    assert _count(session, VocabEntry) == 3
    assert _count(session, GrammarNote) == 1
    assert _count(session, Passage) == 1
    assert _count(session, Question) == 5
    assert _count(session, Dictation) == 1
    listening = session.get(Question, "li-b1-0001")
    assert listening is not None
    assert listening.difficulty == 350
    assert listening.script is not None and listening.script[0]["voice"] == "f1"
    reading_q = session.get(Question, "re-a2-0001-q1")
    assert reading_q is not None
    assert reading_q.passage_id == "re-a2-0001"
    assert reading_q.level == "A2"


def test_import_twice_is_idempotent(session: Session, content_dir: Path) -> None:
    packs = load_packs(content_dir)
    import_packs(session, packs)
    report = import_packs(session, packs)
    assert (report.created, report.updated, report.deactivated) == (0, 0, 0)
    assert _count(session, Question) == 5


def test_edit_keeps_progress(session: Session, content_dir: Path) -> None:
    import_packs(session, load_packs(content_dir))
    question = session.get(Question, "st-b1-0001")
    assert question is not None
    question.difficulty = 410
    session.add(Attempt(question_id="st-b1-0001", chosen=1, correct=True,
                        mode="practice", day=date(2027, 1, 10)))
    session.flush()

    path = content_dir / "structures" / "sample.yaml"
    _edit(path, lambda d: d["items"][0].__setitem__("prompt", "Il faut que vous ___ ici."))
    report = import_packs(session, load_packs(content_dir))

    assert report.updated == 1
    question = session.get(Question, "st-b1-0001")
    assert question is not None
    assert question.prompt == "Il faut que vous ___ ici."
    assert question.difficulty == 410
    assert _count(session, Attempt) == 1


def test_removed_item_deactivated_not_deleted(session: Session, content_dir: Path) -> None:
    import_packs(session, load_packs(content_dir))
    session.add(Attempt(question_id="st-a2-0001", chosen=1, correct=True,
                        mode="practice", day=date(2027, 1, 10)))
    session.flush()

    path = content_dir / "structures" / "sample.yaml"
    _edit(path, lambda d: d["items"].pop(1))
    report = import_packs(session, load_packs(content_dir))

    assert report.deactivated == 1
    question = session.get(Question, "st-a2-0001")
    assert question is not None
    assert question.active is False
    assert _count(session, Attempt) == 1


def test_personal_vocab_untouched(session: Session, content_dir: Path) -> None:
    session.add(VocabEntry(id="pv-1", fr="la flânerie", vi="", source="personal"))
    session.flush()
    report = import_packs(session, load_packs(content_dir))
    personal = session.get(VocabEntry, "pv-1")
    assert personal is not None and personal.active is True
    assert report.deactivated == 0


def test_reimport_preserves_grammar_example_audio_key(session: Session, content_dir: Path) -> None:
    import_packs(session, load_packs(content_dir))
    note = session.get(GrammarNote, "gn-subjonctif")
    assert note is not None
    original_fr = note.examples[0]["fr"] if note.examples else "Il faut que tu viennes."
    note.examples = [{"fr": original_fr, "vi": "vi", "audio_key": "abc123"}]
    session.flush()

    path = content_dir / "grammar_notes" / "sample.yaml"
    examples = [{"fr": original_fr, "vi": "vi updated"}, {"fr": "Nouvel exemple.", "vi": "mới"}]
    _edit(path, lambda d: d["items"][0].__setitem__("examples", examples))
    import_packs(session, load_packs(content_dir))
    updated = session.get(GrammarNote, "gn-subjonctif")
    assert updated is not None
    assert updated.examples[0].get("audio_key") == "abc123"
    assert updated.examples[1].get("audio_key") is None

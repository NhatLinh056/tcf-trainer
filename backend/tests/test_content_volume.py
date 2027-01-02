"""The shipped content meets the minimums of the designs (docs/design.md §8, phase 2 §9)."""

from collections import Counter
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from tcf.content.importer import Pack, load_packs

CONTENT = Path(__file__).resolve().parents[2] / "content"


@pytest.fixture(scope="module")
def packs() -> list[Pack]:
    return load_packs(CONTENT)


def _by_level(packs: list[Pack], kind: str) -> Counter[str]:
    return Counter(item.level for p in packs if p.kind == kind for item in p.items)


def _at_least(counts: Counter[str], minimum: dict[str, int]) -> None:
    for level, n in minimum.items():
        assert counts[level] >= n, f"{level}: {counts[level]} < {n}"


def _notes(packs: list[Pack]) -> list:
    return [item for p in packs if p.kind == "grammar_notes" for item in p.items]


def test_grammar_notes(packs: list[Pack]) -> None:
    grammar = [n for n in _notes(packs) if n.category == "grammar"]
    tips = [n for n in _notes(packs) if n.category == "strategy"]
    assert len(grammar) >= 30
    assert len(tips) >= 6
    for note in grammar:
        assert len(note.examples) >= 3 and note.pitfalls_vi and len(note.quick_check) >= 3, note.id


def test_structures(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "structures"), {"A1": 40, "A2": 90, "B1": 95, "B2": 55})


def test_every_grammar_note_has_eight_questions(packs: list[Pack]) -> None:
    per_note = Counter(item.grammar_note for p in packs if p.kind == "structures"
                       for item in p.items if item.split == "practice")
    short = {n.id: per_note[n.id] for n in _notes(packs)
             if n.category == "grammar" and per_note[n.id] < 8}
    assert not short, short


@pytest.mark.parametrize("form", list("ABCDEFGHIJKLMNOPQRST"))
def test_exam_form(packs: list[Pack], form: str) -> None:
    """Each form mirrors the TCF: 29 listening, 18 structures, 29 reading questions."""
    counts: Counter[str] = Counter()
    levels: set[str] = set()
    for p in packs:
        for item in p.items:
            if getattr(item, "exam_form", None) != form:
                continue
            levels.add(item.level)
            counts[p.kind] += len(item.questions) if p.kind == "reading" else 1
    assert counts == {"listening": 29, "structures": 18, "reading": 29}
    assert {"A1", "C1"} <= levels


def test_vocab(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "vocab"), {"A1": 60, "A2": 200, "B1": 300, "B2": 100})


def test_listening(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "listening"), {"A1": 30, "A2": 45, "B1": 75, "B2": 40})
    practice = [i for p in packs if p.kind == "listening" for i in p.items
                if i.split == "practice" and i.level == "B1"]
    assert len(practice) >= 95
    formats = Counter(i.format for p in packs if p.kind == "listening" for i in p.items)
    assert formats["dialogue"] >= 0.4 * sum(formats.values())


def test_reading(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "reading"), {"A1": 12, "A2": 14, "B1": 18, "B2": 13})
    for p in packs:
        if p.kind == "reading":
            for item in p.items:
                # Practice passages carry 2-3 questions; exam passages may have one, as in the TCF.
                low = 1 if item.split == "exam" else 2
                assert low <= len(item.questions) <= 3, item.id


def test_dictation(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "dictation"), {"A1": 8, "A2": 15, "B1": 16, "B2": 5})
    for p in packs:
        if p.kind == "dictation":
            assert all(4 <= len(item.sentences) <= 8 for item in p.items)


def test_answer_positions_are_spread(packs: list[Pack]) -> None:
    """Options are shown in file order, so the right answer must not sit in one slot."""
    positions: Counter[int] = Counter()
    for p in packs:
        for item in p.items:
            if p.kind in ("structures", "listening"):
                positions[item.answer] += 1
            elif p.kind == "reading":
                positions.update(q.answer for q in item.questions)
    total = sum(positions.values())
    for slot in range(4):
        assert positions[slot] >= 0.15 * total, f"slot {slot}: {positions[slot]} of {total}"


def test_path_units_per_level(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "path"), {"A1": 4, "A2": 8, "B1": 12, "B2": 8})


def test_every_unit_checkpoint_is_full(session: Session, packs: list[Pack]) -> None:
    from tcf.content.importer import import_packs
    from tcf.content.models import Unit
    from tcf.path.service import checkpoint_ids, unit_pool

    import_packs(session, packs)
    thin = []
    for unit in session.query(Unit).all():
        ids = checkpoint_ids(session, unit, date(2027, 1, 10))
        if len(ids) < 10 or len(unit_pool(session, unit, "structures")) < 3:
            thin.append(f"{unit.id}: {len(ids)} questions")
    assert not thin, thin


def test_no_unit_theme_is_thin(packs: list[Pack]) -> None:
    """Every unit has enough listening, reading and dictation items on its own theme."""
    from tcf.sources.gaps import analyze_content_gaps

    assert analyze_content_gaps(packs).unit_gaps == []

"""The shipped content meets the Phase 1 minimums of the design (docs/design.md §8)."""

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


def test_grammar_notes(packs: list[Pack]) -> None:
    assert sum(len(p.items) for p in packs if p.kind == "grammar_notes") >= 20


def test_structures(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "structures"), {"A2": 30, "B1": 60, "B2": 30})


def test_vocab(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "vocab"), {"A2": 200, "B1": 300, "B2": 100})


def test_listening(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "listening"), {"A2": 20, "B1": 40, "B2": 20})
    formats = Counter(i.format for p in packs if p.kind == "listening" for i in p.items)
    assert formats["dialogue"] >= 0.4 * sum(formats.values())


def test_reading(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "reading"), {"A2": 5, "B1": 10, "B2": 5})
    for p in packs:
        if p.kind == "reading":
            for item in p.items:
                # Practice passages carry 2-3 questions; exam passages may have one, as in the TCF.
                low = 1 if item.split == "exam" else 2
                assert low <= len(item.questions) <= 3, item.id


def test_dictation(packs: list[Pack]) -> None:
    _at_least(_by_level(packs, "dictation"), {"A2": 10, "B1": 15, "B2": 5})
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
    _at_least(_by_level(packs, "path"), {"A2": 8, "B1": 12, "B2": 8})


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

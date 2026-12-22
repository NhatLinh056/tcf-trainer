"""Analyze content coverage per learning-path unit and suggest source targets."""

from collections import Counter
from dataclasses import dataclass

from tcf.content.importer import Pack
from tcf.content.schemas import (
    DictationItem,
    ListeningItem,
    ReadingItem,
    StructuresItem,
    UnitItem,
    VocabItem,
)
from tcf.sources.lexicon import LEVELS

UNIT_TARGETS: dict[str, int] = {
    "reading": 2,
    "listening": 4,
    "dictation": 1,
    "vocab": 15,
}
STRUCTURES_PER_NOTE = 8
SOURCE_KIND: dict[str, str] = {
    "tatoeba": "dictation",
    "common-voice": "dictation",
    "service-public": "reading",
    "wikinews": "reading",
}


@dataclass(frozen=True)
class ContentGap:
    unit_id: str
    level: str
    theme: str
    kind: str
    current: int
    target: int
    deficit: int


@dataclass
class GapReport:
    unit_gaps: list[ContentGap]
    unit_counts: list[ContentGap]
    vocab_total: int
    vocab_missing_human_audio: int
    level_totals: dict[str, dict[str, int]]


def analyze_content_gaps(packs: list[Pack]) -> GapReport:
    """Count practice coverage across every unit, level, and vocab audio coverage."""
    units: list[UnitItem] = []
    counts: dict[str, Counter[tuple[str, str]]] = {
        "reading": Counter(),
        "listening": Counter(),
        "dictation": Counter(),
        "vocab": Counter(),
    }
    level_totals: dict[str, dict[str, int]] = {
        kind: {} for kind in ("listening", "structures", "reading", "dictation", "vocab")
    }
    vocab_total = vocab_missing_audio = 0

    for pack in packs:
        for item in pack.items:
            if isinstance(item, UnitItem):
                units.append(item)
            elif isinstance(item, ReadingItem):
                if item.split == "practice":
                    counts["reading"][(item.level, item.topic)] += 1
                    level_totals["reading"][item.level] = (
                        level_totals["reading"].get(item.level, 0) + 1
                    )
            elif isinstance(item, ListeningItem):
                if item.split == "practice":
                    counts["listening"][(item.level, item.topic)] += 1
                    level_totals["listening"][item.level] = (
                        level_totals["listening"].get(item.level, 0) + 1
                    )
            elif isinstance(item, DictationItem):
                if item.split == "practice":
                    counts["dictation"][(item.level, item.topic)] += 1
                    level_totals["dictation"][item.level] = (
                        level_totals["dictation"].get(item.level, 0) + 1
                    )
            elif isinstance(item, StructuresItem):
                if item.split == "practice":
                    level_totals["structures"][item.level] = (
                        level_totals["structures"].get(item.level, 0) + 1
                    )
            elif isinstance(item, VocabItem):
                vocab_total += 1
                if item.audio is None:
                    vocab_missing_audio += 1
                counts["vocab"][(item.level, item.theme)] += 1
                level_totals["vocab"][item.level] = level_totals["vocab"].get(item.level, 0) + 1

    unit_counts: list[ContentGap] = []
    for unit in sorted(units, key=lambda u: (LEVELS.index(u.level), u.order, u.id)):
        for kind, target in UNIT_TARGETS.items():
            current = counts[kind][(unit.level, unit.theme)]
            deficit = max(0, target - current)
            unit_counts.append(ContentGap(
                unit_id=unit.id,
                level=unit.level,
                theme=unit.theme,
                kind=kind,
                current=current,
                target=target,
                deficit=deficit,
            ))

    unit_gaps = sorted(
        [g for g in unit_counts if g.deficit > 0],
        key=lambda g: (-g.deficit, LEVELS.index(g.level), g.kind, g.unit_id),
    )
    return GapReport(
        unit_gaps=unit_gaps,
        unit_counts=unit_counts,
        vocab_total=vocab_total,
        vocab_missing_human_audio=vocab_missing_audio,
        level_totals=level_totals,
    )


def gap_targets_for_source(
    report: GapReport, source: str, max_pairs: int = 5
) -> list[tuple[str, str]]:
    """Return prioritized ``(level, theme)`` pairs for ``source``."""
    kind = SOURCE_KIND.get(source, "reading")
    allowed_levels = {"B1", "B2", "C1"} if source == "wikinews" else set(LEVELS)
    rows = [g for g in report.unit_counts if g.kind == kind and g.level in allowed_levels]
    deficits = sorted(
        [g for g in rows if g.deficit > 0],
        key=lambda g: (-g.deficit, g.current, LEVELS.index(g.level), g.theme),
    )
    fallback = sorted(
        [g for g in rows if g.deficit == 0],
        key=lambda g: (g.current, LEVELS.index(g.level), g.theme),
    )
    selected: list[tuple[str, str]] = []
    for row in deficits + fallback:
        pair = (row.level, row.theme)
        if pair not in selected:
            selected.append(pair)
        if len(selected) >= max_pairs:
            break
    return selected

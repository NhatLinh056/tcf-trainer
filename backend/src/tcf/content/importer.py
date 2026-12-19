"""Load, validate and import the YAML content packs.

``load_packs`` validates everything and reports *all* problems at once.
``import_packs`` upserts by id, so running it again is harmless: edited items
are updated, removed items are deactivated (never deleted, to keep progress),
and a question's learned ``difficulty`` is never reset.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, GrammarNote, Passage, Question, VocabEntry
from tcf.content.schemas import (
    ITEM_MODELS,
    DictationItem,
    GrammarNoteItem,
    ListeningItem,
    ReadingItem,
    StructuresItem,
    VocabItem,
)
from tcf.rating import LEVEL_RATING


class ContentError(Exception):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors


@dataclass
class Pack:
    kind: str
    path: str
    items: list[Any] = field(default_factory=list)


@dataclass
class ImportReport:
    created: int = 0
    updated: int = 0
    deactivated: int = 0


def _format_validation(rel: str, item_id: str, exc: ValidationError) -> list[str]:
    out = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "item"
        out.append(f"{rel}: {item_id}: {loc}: {err['msg']}")
    return out


def load_packs(content_dir: Path) -> list[Pack]:
    """Read every ``<kind>/<name>.yaml`` under ``content_dir``.

    Raises ContentError listing every problem found.
    """
    if not content_dir.is_dir():
        raise ContentError([f"{content_dir}: content directory not found"])
    errors: list[str] = []
    packs: list[Pack] = []
    seen: dict[str, str] = {}

    def claim(item_id: str, rel: str) -> None:
        if item_id in seen:
            errors.append(f"{rel}: {item_id}: duplicate id (also in {seen[item_id]})")
        else:
            seen[item_id] = rel

    for path in sorted(content_dir.glob("*/*.yaml")):
        rel = path.relative_to(content_dir).as_posix()
        try:
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: invalid YAML: {exc}")
            continue
        if not isinstance(raw, dict) or raw.get("kind") not in ITEM_MODELS:
            errors.append(f"{rel}: 'kind' must be one of {sorted(ITEM_MODELS)}")
            continue
        if not isinstance(raw.get("items"), list):
            errors.append(f"{rel}: 'items' must be a list")
            continue

        kind = raw["kind"]
        model = ITEM_MODELS[kind]
        pack = Pack(kind=kind, path=rel)
        for index, raw_item in enumerate(raw["items"]):
            item_id = f"#{index}"
            if isinstance(raw_item, dict) and raw_item.get("id"):
                item_id = str(raw_item["id"])
            try:
                item = model.model_validate(raw_item)
            except ValidationError as exc:
                errors.extend(_format_validation(rel, item_id, exc))
                continue
            claim(item.id, rel)
            if isinstance(item, ReadingItem):
                for q in item.questions:
                    claim(q.id, rel)
            pack.items.append(item)
        packs.append(pack)

    note_ids = {i.id for p in packs if p.kind == "grammar_notes" for i in p.items}
    for pack in packs:
        for item in pack.items:
            if isinstance(item, StructuresItem) and item.grammar_note and (
                item.grammar_note not in note_ids
            ):
                errors.append(
                    f"{pack.path}: {item.id}: grammar_note '{item.grammar_note}' does not exist"
                )

    if errors:
        raise ContentError(errors)
    return packs


def _choice_fields(item: BaseModel) -> dict[str, Any]:
    return {
        "prompt": item.prompt,  # type: ignore[attr-defined]
        "options": item.options,  # type: ignore[attr-defined]
        "answer": item.answer,  # type: ignore[attr-defined]
        "explanation_vi": item.explanation_vi,  # type: ignore[attr-defined]
    }


def _rows(packs: list[Pack]) -> list[tuple[Any, str, dict[str, Any]]]:
    """Flatten packs into (model, id, column values) triples."""
    rows: list[tuple[Any, str, dict[str, Any]]] = []
    for pack in packs:
        for item in pack.items:
            if isinstance(item, VocabItem):
                rows.append((VocabEntry, item.id, {
                    "fr": item.fr, "vi": item.vi, "pos": item.pos, "gender": item.gender,
                    "level": item.level, "theme": item.theme, "example_fr": item.example_fr,
                    "example_vi": item.example_vi, "source": "content",
                }))
            elif isinstance(item, GrammarNoteItem):
                rows.append((GrammarNote, item.id, {
                    "level": item.level, "title": item.title, "body_md": item.body_md,
                }))
            elif isinstance(item, StructuresItem):
                rows.append((Question, item.id, {
                    "section": "structures", "level": item.level, "topic": item.topic,
                    "grammar_note_id": item.grammar_note, "passage_id": None, "format": None,
                    "script": None, **_choice_fields(item),
                }))
            elif isinstance(item, ListeningItem):
                rows.append((Question, item.id, {
                    "section": "listening", "level": item.level, "topic": item.topic,
                    "grammar_note_id": None, "passage_id": None, "format": item.format,
                    "script": [t.model_dump() for t in item.script], **_choice_fields(item),
                }))
            elif isinstance(item, ReadingItem):
                rows.append((Passage, item.id, {
                    "level": item.level, "topic": item.topic, "format": item.format,
                    "title": item.title, "text": item.text,
                }))
                for q in item.questions:
                    rows.append((Question, q.id, {
                        "section": "reading", "level": item.level, "topic": item.topic,
                        "grammar_note_id": None, "passage_id": item.id, "format": item.format,
                        "script": None, **_choice_fields(q),
                    }))
            elif isinstance(item, DictationItem):
                rows.append((Dictation, item.id, {
                    "level": item.level, "topic": item.topic, "title": item.title,
                    "voice": item.voice, "sentences": item.sentences,
                }))
    # Parents first so foreign keys resolve within the flush.
    order: dict[Any, int] = {GrammarNote: 0, Passage: 1, VocabEntry: 2, Question: 3, Dictation: 4}
    rows.sort(key=lambda r: order[r[0]])
    return rows


def import_packs(session: Session, packs: list[Pack]) -> ImportReport:
    report = ImportReport()
    models: tuple[Any, ...] = (GrammarNote, Passage, VocabEntry, Question, Dictation)
    seen: dict[Any, set[str]] = {m: set() for m in models}
    for model, item_id, values in _rows(packs):
        seen[model].add(item_id)
        row = session.get(model, item_id)
        if row is None:
            extra: dict[str, Any] = {"active": True}
            if model is Question:
                extra["difficulty"] = LEVEL_RATING[values["level"]]
            if model is Dictation:
                extra["audio_keys"] = [None] * len(values["sentences"])
            session.add(model(id=item_id, **values, **extra))
            report.created += 1
            continue
        changed = not row.active
        for key, value in values.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if model is Dictation and len(row.audio_keys) != len(row.sentences):
            row.audio_keys = [None] * len(row.sentences)
        row.active = True
        report.updated += int(changed)
    session.flush()

    for model, ids in seen.items():
        stmt: Any = select(model).where(model.active.is_(True))
        if model is VocabEntry:
            stmt = stmt.where(VocabEntry.source == "content")
        for row in session.scalars(stmt):
            if row.id not in ids:
                row.active = False
                report.deactivated += 1
    session.flush()
    return report

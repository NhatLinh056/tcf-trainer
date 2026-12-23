"""Load, validate and import the YAML content packs.

``load_packs`` validates everything and reports *all* problems at once.
``import_packs`` upserts by id, so running it again is harmless: edited items
are updated, removed items are deactivated (never deleted, to keep progress),
and a question's learned ``difficulty`` is never reset.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import Dictation, GrammarNote, Passage, Question, Unit, VocabEntry
from tcf.content.schemas import (
    ITEM_MODELS,
    PUBLIC_LICENCES,
    DictationItem,
    GrammarNoteItem,
    ListeningItem,
    ReadingItem,
    StructuresItem,
    UnitItem,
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


def load_packs(content_dir: Path, local_dirs: Sequence[Path] = ()) -> list[Pack]:
    """Read every ``<kind>/<name>.yaml`` under ``content_dir`` and each local directory.

    ``content_dir`` is public (it is committed to the repository), so items there
    must be original or carry a licence from ``PUBLIC_LICENCES``. Local
    directories are git-ignored and accept any licence. Pack paths from a local
    directory are prefixed with its folder name.

    Raises ContentError listing every problem found.
    """
    roots = [(content_dir, True), *((d, False) for d in local_dirs)]
    errors: list[str] = []
    packs: list[Pack] = []
    seen: dict[str, str] = {}

    def claim(item_id: str, rel: str) -> None:
        if item_id in seen:
            errors.append(f"{rel}: {item_id}: duplicate id (also in {seen[item_id]})")
        else:
            seen[item_id] = rel

    for root, public in roots:
        if not root.is_dir():
            errors.append(f"{root}: content directory not found")
            continue
        for path in sorted(root.glob("*/*.yaml")):
            rel = path.relative_to(root).as_posix()
            if not public:
                rel = f"{root.name}/{rel}"
            pack = _load_pack(path, rel, errors)
            if pack is None:
                continue
            for item in pack.items:
                claim(item.id, rel)
                for sub in [*getattr(item, "questions", []), *getattr(item, "quick_check", [])]:
                    claim(sub.id, rel)
                source = getattr(item, "source", None)
                if public and source is not None and source.licence not in PUBLIC_LICENCES:
                    errors.append(f"{rel}: {item.id}: licence {source.licence} is not allowed "
                                  "in the public content directory (use content-local/)")
                audio = getattr(item, "audio", None)
                for ref in audio if isinstance(audio, list) else [audio] if audio else []:
                    if public and ref.licence not in PUBLIC_LICENCES:
                        errors.append(f"{rel}: {item.id}: recording licence {ref.licence} is not "
                                      "allowed in the public content directory "
                                      "(use content-local/)")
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
            if isinstance(item, UnitItem):
                errors += [f"{pack.path}: {item.id}: grammar note '{n}' does not exist"
                           for n in item.grammar_note_ids if n not in note_ids]

    if errors:
        raise ContentError(errors)
    return packs


def _load_pack(path: Path, rel: str, errors: list[str]) -> Pack | None:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"{rel}: invalid YAML: {exc}")
        return None
    if not isinstance(raw, dict) or raw.get("kind") not in ITEM_MODELS:
        errors.append(f"{rel}: 'kind' must be one of {sorted(ITEM_MODELS)}")
        return None
    if not isinstance(raw.get("items"), list):
        errors.append(f"{rel}: 'items' must be a list")
        return None
    model = ITEM_MODELS[raw["kind"]]
    pack = Pack(kind=raw["kind"], path=rel)
    for index, raw_item in enumerate(raw["items"]):
        item_id = f"#{index}"
        if isinstance(raw_item, dict) and raw_item.get("id"):
            item_id = str(raw_item["id"])
        try:
            pack.items.append(model.model_validate(raw_item))
        except ValidationError as exc:
            errors.extend(_format_validation(rel, item_id, exc))
    return pack


def _choice_fields(item: BaseModel) -> dict[str, Any]:
    return {
        "prompt": item.prompt,  # type: ignore[attr-defined]
        "options": item.options,  # type: ignore[attr-defined]
        "answer": item.answer,  # type: ignore[attr-defined]
        "explanation_vi": item.explanation_vi,  # type: ignore[attr-defined]
    }


def _provenance(item: BaseModel) -> dict[str, Any]:
    source = getattr(item, "source", None)
    return {
        "split": getattr(item, "split", "practice"),
        "exam_form": getattr(item, "exam_form", None),
        "source_info": source.model_dump(mode="json") if source else None,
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
                    "audio_ref": item.audio.model_dump() if item.audio else None,
                }))
            elif isinstance(item, GrammarNoteItem):
                rows.append((GrammarNote, item.id, {
                    "level": item.level, "title": item.title, "body_md": item.body_md,
                    "category": item.category, "order": item.order,
                    "examples": [e.model_dump() for e in item.examples],
                    "pitfalls_vi": item.pitfalls_vi,
                }))
                for qc in item.quick_check:
                    rows.append((Question, qc.id, {
                        "section": "structures", "level": item.level, "topic": item.id,
                        "grammar_note_id": item.id, "passage_id": None, "format": "quick_check",
                        "script": None, "evidence": None, "split": "practice",
                        "exam_form": None, "source_info": None, **_choice_fields(qc),
                    }))
            elif isinstance(item, StructuresItem):
                rows.append((Question, item.id, {
                    "section": "structures", "level": item.level, "topic": item.topic,
                    "grammar_note_id": item.grammar_note, "passage_id": None, "format": None,
                    "script": None, "evidence": None, **_provenance(item),
                    **_choice_fields(item),
                }))
            elif isinstance(item, ListeningItem):
                rows.append((Question, item.id, {
                    "section": "listening", "level": item.level, "topic": item.topic,
                    "grammar_note_id": None, "passage_id": None, "format": item.format,
                    "script": [t.model_dump() for t in item.script], "evidence": item.evidence,
                    **_provenance(item), **_choice_fields(item),
                }))
            elif isinstance(item, ReadingItem):
                rows.append((Passage, item.id, {
                    "level": item.level, "topic": item.topic, "format": item.format,
                    "title": item.title, "text": item.text, **_provenance(item),
                }))
                for q in item.questions:
                    rows.append((Question, q.id, {
                        "section": "reading", "level": item.level, "topic": item.topic,
                        "grammar_note_id": None, "passage_id": item.id, "format": item.format,
                        "script": None, "evidence": q.evidence, **_provenance(item),
                        **_choice_fields(q),
                    }))
            elif isinstance(item, DictationItem):
                rows.append((Dictation, item.id, {
                    "level": item.level, "topic": item.topic, "title": item.title,
                    "voice": item.voice, "sentences": item.sentences,
                    "audio_refs": [a.model_dump() for a in item.audio] if item.audio else None,
                    **_provenance(item),
                }))
            elif isinstance(item, UnitItem):
                rows.append((Unit, item.id, {
                    "level": item.level, "order": item.order, "title_vi": item.title_vi,
                    "grammar_note_ids": item.grammar_note_ids, "theme": item.theme,
                    "format_focus": item.format_focus,
                }))
    # Parents first so foreign keys resolve within the flush.
    order: dict[Any, int] = {GrammarNote: 0, Passage: 1, VocabEntry: 2, Question: 3, Dictation: 4,
                             Unit: 5}
    rows.sort(key=lambda r: order[r[0]])
    return rows


def import_packs(session: Session, packs: list[Pack]) -> ImportReport:
    report = ImportReport()
    models: tuple[Any, ...] = (GrammarNote, Passage, VocabEntry, Question, Dictation, Unit)
    existing_by_model: dict[Any, dict[str, Any]] = {
        m: {r.id: r for r in session.scalars(select(m))} for m in models
    }
    seen: dict[Any, set[str]] = {m: set() for m in models}
    for model, item_id, values in _rows(packs):
        seen[model].add(item_id)
        row = existing_by_model[model].get(item_id)
        if row is None:
            extra: dict[str, Any] = {"active": True}
            if model is Question:
                extra["difficulty"] = LEVEL_RATING[values["level"]]
            if model is Dictation:
                extra["audio_keys"] = [None] * len(values["sentences"])
            new_row = model(id=item_id, **values, **extra)
            session.add(new_row)
            existing_by_model[model][item_id] = new_row
            report.created += 1
            continue
        changed = not row.active
        for key, value in values.items():
            if model is GrammarNote and key == "examples":
                existing = {
                    ex["fr"]: ex["audio_key"]
                    for ex in (row.examples or [])
                    if ex.get("audio_key")
                }
                value = [
                    ({**ex, "audio_key": existing[ex["fr"]]} if ex["fr"] in existing else ex)
                    for ex in value
                ]
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if model is Dictation and len(row.audio_keys) != len(row.sentences):
            row.audio_keys = [None] * len(row.sentences)
        row.active = True
        report.updated += int(changed)
    session.flush()

    for model, ids in seen.items():
        for row in existing_by_model[model].values():
            if not row.active:
                continue
            if model is VocabEntry and row.source != "content":
                continue
            if row.id not in ids:
                row.active = False
                report.deactivated += 1
    session.flush()
    return report

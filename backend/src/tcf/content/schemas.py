"""Pydantic schemas for content pack items (one model per ``kind``)."""

from datetime import date
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Level = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
Voice = Literal["f1", "f2", "m1", "m2"]
Kind = Literal[
    "vocab", "grammar_notes", "structures", "listening", "reading", "dictation", "path",
]
Licence = Literal[
    "original", "CC0-1.0", "CC-BY-2.0-FR", "CC-BY-2.5", "CC-BY-4.0", "CC-BY-SA-4.0",
    "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "etalab-2.0", "unknown",
]
# Licences allowed in the public ``content/`` directory (the repository is public).
PUBLIC_LICENCES: frozenset[str] = frozenset({
    "original", "CC0-1.0", "CC-BY-2.0-FR", "CC-BY-2.5", "CC-BY-4.0", "CC-BY-SA-4.0",
    "etalab-2.0",
})


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-]*$")


class _Choice(BaseModel):
    """Shared fields of every multiple-choice question."""

    prompt: str = Field(min_length=1)
    options: list[str] = Field(min_length=4, max_length=4)
    answer: int = Field(ge=0, le=3)
    explanation_vi: str = Field(min_length=1)

    @field_validator("options")
    @classmethod
    def _options_distinct(cls, value: list[str]) -> list[str]:
        cleaned = [o.strip() for o in value]
        if any(not o for o in cleaned):
            raise ValueError("options must not be empty")
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("options must be distinct")
        return cleaned


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SourceInfo(_Strict):
    """Where an item that was not written for this project comes from."""

    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    licence: Licence
    author: str | None = None
    retrieved: date


class AudioRef(_Strict):
    """A recording by a real person, downloaded once by ``tcf audio build``."""

    url: str = Field(min_length=1)
    licence: Licence
    author: str = Field(min_length=1)


class _Provenance(BaseModel):
    """Source, practice/exam split and how the level was set."""

    source: SourceInfo | None = None
    split: Literal["practice", "exam"] = "practice"
    exam_form: str | None = Field(default=None, pattern=r"^[A-Z]$")
    level_source: Literal["auto", "reviewed"] = "reviewed"

    @model_validator(mode="after")
    def _form_matches_split(self) -> Self:
        if self.split == "exam" and not self.exam_form:
            raise ValueError("exam_form is required when split is 'exam'")
        if self.split == "practice" and self.exam_form:
            raise ValueError("exam_form is only allowed when split is 'exam'")
        return self


class VocabItem(_Item):
    fr: str = Field(min_length=1)
    vi: str = Field(min_length=1)
    pos: Literal["noun", "verb", "adj", "adv", "expr", "other"]
    gender: Literal["m", "f"] | None = None
    level: Level
    theme: str = Field(min_length=1)
    example_fr: str | None = None
    example_vi: str | None = None
    audio: AudioRef | None = None  # a real person saying the word (Lingua Libre)


class Example(_Strict):
    fr: str = Field(min_length=1)
    vi: str = Field(min_length=1)


class QuickCheck(_Item, _Choice):
    pass


class GrammarNoteItem(_Item):
    level: Level
    title: str = Field(min_length=1)
    body_md: str = Field(min_length=1)
    category: Literal["grammar", "strategy"] = "grammar"
    order: int = 0
    examples: list[Example] = Field(default_factory=list)
    pitfalls_vi: str | None = None
    quick_check: list[QuickCheck] = Field(default_factory=list)


class StructuresItem(_Item, _Choice, _Provenance):
    level: Level
    topic: str = Field(min_length=1)
    grammar_note: str | None = None


class ScriptTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    voice: Voice
    text: str = Field(min_length=1)


class ListeningItem(_Item, _Choice, _Provenance):
    level: Level
    topic: str = Field(min_length=1)
    format: Literal["dialogue", "announcement", "voicemail", "interview", "news"]
    script: list[ScriptTurn] = Field(min_length=1)
    evidence: str | None = None


class ReadingQuestion(_Item, _Choice):
    evidence: str | None = None


class ReadingItem(_Item, _Provenance):
    level: Level
    topic: str = Field(min_length=1)
    format: Literal["notice", "email", "ad", "article", "letter"]
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    questions: list[ReadingQuestion] = Field(min_length=1)


class DictationItem(_Item, _Provenance):
    level: Level
    topic: str = Field(min_length=1)
    title: str = Field(min_length=1)
    voice: Voice
    sentences: list[str] = Field(min_length=1)
    audio: list[AudioRef] | None = None

    @model_validator(mode="after")
    def _one_recording_per_sentence(self) -> Self:
        if self.audio is not None and len(self.audio) != len(self.sentences):
            raise ValueError("audio must have one recording per sentence")
        return self


class UnitItem(_Item):
    """One unit of the learning path."""

    level: Level
    order: int
    title_vi: str = Field(min_length=1)
    grammar_note_ids: list[str] = Field(min_length=1)
    theme: str = Field(min_length=1)
    format_focus: str | None = None


ITEM_MODELS: dict[str, type[_Item]] = {
    "vocab": VocabItem,
    "grammar_notes": GrammarNoteItem,
    "structures": StructuresItem,
    "listening": ListeningItem,
    "reading": ReadingItem,
    "dictation": DictationItem,
    "path": UnitItem,
}

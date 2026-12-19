"""Pydantic schemas for content pack items (one model per ``kind``)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Level = Literal["A1", "A2", "B1", "B2", "C1", "C2"]
Voice = Literal["f1", "f2", "m1", "m2"]
Kind = Literal["vocab", "grammar_notes", "structures", "listening", "reading", "dictation"]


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


class VocabItem(_Item):
    fr: str = Field(min_length=1)
    vi: str = Field(min_length=1)
    pos: Literal["noun", "verb", "adj", "adv", "expr", "other"]
    gender: Literal["m", "f"] | None = None
    level: Level
    theme: str = Field(min_length=1)
    example_fr: str | None = None
    example_vi: str | None = None


class GrammarNoteItem(_Item):
    level: Level
    title: str = Field(min_length=1)
    body_md: str = Field(min_length=1)


class StructuresItem(_Item, _Choice):
    level: Level
    topic: str = Field(min_length=1)
    grammar_note: str | None = None


class ScriptTurn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    voice: Voice
    text: str = Field(min_length=1)


class ListeningItem(_Item, _Choice):
    level: Level
    topic: str = Field(min_length=1)
    format: Literal["dialogue", "announcement", "voicemail", "interview", "news"]
    script: list[ScriptTurn] = Field(min_length=1)


class ReadingQuestion(_Item, _Choice):
    pass


class ReadingItem(_Item):
    level: Level
    topic: str = Field(min_length=1)
    format: Literal["notice", "email", "ad", "article", "letter"]
    title: str = Field(min_length=1)
    text: str = Field(min_length=1)
    questions: list[ReadingQuestion] = Field(min_length=1)


class DictationItem(_Item):
    level: Level
    topic: str = Field(min_length=1)
    title: str = Field(min_length=1)
    voice: Voice
    sentences: list[str] = Field(min_length=1)


ITEM_MODELS: dict[str, type[_Item]] = {
    "vocab": VocabItem,
    "grammar_notes": GrammarNoteItem,
    "structures": StructuresItem,
    "listening": ListeningItem,
    "reading": ReadingItem,
    "dictation": DictationItem,
}

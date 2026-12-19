"""Learning content imported from the YAML packs in ``content/``.

Rows are never deleted by an import: items removed from the packs are marked
``active = False`` so that progress pointing at them survives.
"""

from typing import Any

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tcf.db import Base


class VocabEntry(Base):
    __tablename__ = "vocab_entries"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    fr: Mapped[str] = mapped_column(String(200), index=True)
    vi: Mapped[str] = mapped_column(String(400), default="")
    pos: Mapped[str] = mapped_column(String(16), default="other")
    gender: Mapped[str | None] = mapped_column(String(1))
    level: Mapped[str] = mapped_column(String(2), default="B1")
    theme: Mapped[str] = mapped_column(String(64), default="personnel")
    example_fr: Mapped[str | None] = mapped_column(Text)
    example_vi: Mapped[str | None] = mapped_column(Text)
    audio_key: Mapped[str | None] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(16), default="content")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class GrammarNote(Base):
    __tablename__ = "grammar_notes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    title: Mapped[str] = mapped_column(String(200))
    body_md: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Passage(Base):
    __tablename__ = "passages"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    topic: Mapped[str] = mapped_column(String(64))
    format: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    questions: Mapped[list["Question"]] = relationship(
        back_populates="passage", order_by="Question.id"
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    section: Mapped[str] = mapped_column(String(16), index=True)
    level: Mapped[str] = mapped_column(String(2))
    topic: Mapped[str] = mapped_column(String(64))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)
    answer: Mapped[int] = mapped_column(Integer)
    explanation_vi: Mapped[str] = mapped_column(Text)
    grammar_note_id: Mapped[str | None] = mapped_column(ForeignKey("grammar_notes.id"))
    passage_id: Mapped[str | None] = mapped_column(ForeignKey("passages.id"))
    format: Mapped[str | None] = mapped_column(String(16))
    script: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    audio_key: Mapped[str | None] = mapped_column(String(32))
    difficulty: Mapped[float] = mapped_column(Float)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    passage: Mapped[Passage | None] = relationship(back_populates="questions")


class Dictation(Base):
    __tablename__ = "dictations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    topic: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    voice: Mapped[str] = mapped_column(String(8))
    sentences: Mapped[list[str]] = mapped_column(JSON)
    audio_keys: Mapped[list[str | None]] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

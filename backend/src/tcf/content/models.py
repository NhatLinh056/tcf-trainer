"""Learning content imported from the YAML packs in ``content/``.

Rows are never deleted by an import: items removed from the packs are marked
``active = False`` so that progress pointing at them survives.
"""

from datetime import date
from typing import Any

from sqlalchemy import JSON, Boolean, Date, Float, ForeignKey, Integer, String, Text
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
    audio_ref: Mapped[dict[str, Any] | None] = mapped_column(JSON)  # real recording, if any
    source: Mapped[str] = mapped_column(String(16), default="content")
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class GrammarNote(Base):
    __tablename__ = "grammar_notes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    title: Mapped[str] = mapped_column(String(200))
    body_md: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(16), default="grammar")
    order: Mapped[int] = mapped_column(Integer, default=0)
    examples: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    pitfalls_vi: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class _Provenance:
    """Columns shared by content that can come from outside or be held out for exams."""

    split: Mapped[str] = mapped_column(String(8), default="practice", index=True)
    exam_form: Mapped[str | None] = mapped_column(String(4))
    source_info: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class Passage(_Provenance, Base):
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


class Question(_Provenance, Base):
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
    evidence: Mapped[str | None] = mapped_column(Text)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

    passage: Mapped[Passage | None] = relationship(back_populates="questions")


class Dictation(_Provenance, Base):
    __tablename__ = "dictations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    topic: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    voice: Mapped[str] = mapped_column(String(8))
    sentences: Mapped[list[str]] = mapped_column(JSON)
    audio_keys: Mapped[list[str | None]] = mapped_column(JSON, default=list)
    audio_refs: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Unit(Base):
    """A unit of the learning path: one or two grammar notes, a theme and a level."""

    __tablename__ = "units"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(2))
    order: Mapped[int] = mapped_column(Integer)
    title_vi: Mapped[str] = mapped_column(String(200))
    grammar_note_ids: Mapped[list[str]] = mapped_column(JSON)
    theme: Mapped[str] = mapped_column(String(64))
    format_focus: Mapped[str | None] = mapped_column(String(16))
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class QuestionFlag(Base):
    """A learner's report that a question is wrong; the question is hidden until fixed."""

    __tablename__ = "question_flags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    day: Mapped[date] = mapped_column(Date)


class QuestionBookmark(Base):
    """A learner-saved question for targeted review, with an optional personal note."""

    __tablename__ = "question_bookmarks"

    question_id: Mapped[str] = mapped_column(ForeignKey("questions.id"), primary_key=True)
    note: Mapped[str] = mapped_column(Text, default="")
    day: Mapped[date] = mapped_column(Date)


class GrammarNoteBookmark(Base):
    """A pinned grammar note or personal memory cue for the learner's handbook."""

    __tablename__ = "grammar_note_bookmarks"

    note_id: Mapped[str] = mapped_column(ForeignKey("grammar_notes.id"), primary_key=True)
    pinned: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(Text, default="")
    day: Mapped[date] = mapped_column(Date)

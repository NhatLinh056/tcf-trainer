"""Vocabulary: FSRS review queue, learning new words, lookup and the personal word book."""

import csv
import io
import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tcf.audio.builder import (
    VOCAB_VOICE,
    audio_key,
    ensure_vocab_audio,
    human_key,
    piper_voice_ready,
)
from tcf.audio.synth import PiperSynthesizer
from tcf.audio.urls import audio_url_for
from tcf.config import Settings, get_settings
from tcf.content.models import VocabEntry
from tcf.db import get_session
from tcf.practice.models import SkillRating
from tcf.rating import START_RATING, level_for
from tcf.sources.lexicon import Lexicon, load_optional_lexicon
from tcf.vocab import srs
from tcf.vocab.models import VocabCard, VocabReview
from tcf.vocab.service import ensure_card, find_entries

router = APIRouter(prefix="/vocab", tags=["vocab"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"]


class HumanAudio(BaseModel):
    """A recording of the word by a real person, with the credit its licence asks for."""

    url: str
    author: str
    licence: str


class EntryOut(BaseModel):
    id: str
    fr: str
    vi: str
    pos: str
    gender: str | None
    level: str
    theme: str
    example_fr: str | None
    example_vi: str | None
    source: str
    audio_url: str | None
    human_audio: HumanAudio | None = None
    ipa: str | None = None


class LexiconInfoOut(BaseModel):
    form: str
    lemma: str
    ipa: str | None = None
    lemma_ipa: str | None = None
    pos: str | None = None
    pos_raw: str | None = None
    gender: str | None = None
    level: str
    verb_info: str | None = None
    suggested_fr: str


class CardOut(BaseModel):
    entry: EntryOut
    due: datetime


class EntryPage(BaseModel):
    total: int
    items: list[EntryOut]


class ReviewIn(BaseModel):
    entry_id: str
    rating: int = Field(ge=1, le=4)
    day: date


class LearnIn(BaseModel):
    count: int = Field(ge=1, le=50)
    day: date
    entry_ids: list[str] | None = None  # the words chosen by today's plan


class PersonalIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    fr: str = Field(min_length=1, max_length=200)
    vi: str = Field(default="", max_length=400)
    example_fr: str | None = None


class PersonalPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    fr: str | None = Field(default=None, min_length=1, max_length=200)
    vi: str | None = Field(default=None, max_length=400)
    example_fr: str | None = None


_VOWELS = frozenset("aeiouyàâéèêëîïôùûüœæ")


def map_lexique_pos(pos_raw: str | None) -> str | None:
    if not pos_raw:
        return None
    if pos_raw == "NOM":
        return "noun"
    if pos_raw in ("VER", "AUX"):
        return "verb"
    if pos_raw.startswith("ADJ"):
        return "adj"
    if pos_raw == "ADV":
        return "adv"
    return "other"


def suggested_french_form(lemma: str, pos: str | None, gender: str | None) -> str:
    if pos == "noun" and lemma and " " not in lemma and "'" not in lemma:
        first = lemma[0].lower()
        if first in _VOWELS:
            return f"l'{lemma}"
        if first == "h":
            return lemma
        if gender == "m":
            return f"le {lemma}"
        if gender == "f":
            return f"la {lemma}"
    return lemma


def lexicon_info_out(word: str, lexicon: Lexicon | None) -> LexiconInfoOut | None:
    if lexicon is None:
        return None
    info = lexicon.info_of(word)
    if info is None:
        return None
    lemma_info = lexicon.entries.get(info.lemma)
    pos_raw = info.pos or (lemma_info.pos if lemma_info else None)
    pos = map_lexique_pos(pos_raw)
    gender = info.gender or (lemma_info.gender if lemma_info else None)
    return LexiconInfoOut(
        form=info.form,
        lemma=info.lemma,
        ipa=info.ipa,
        lemma_ipa=lemma_info.ipa if lemma_info else None,
        pos=pos,
        pos_raw=pos_raw,
        gender=gender,
        level=info.level,
        verb_info=info.verb_info,
        suggested_fr=suggested_french_form(info.lemma, pos, gender),
    )


def entry_out(
    entry: VocabEntry, settings: Settings, lexicon: Lexicon | None = None
) -> EntryOut:
    return EntryOut(
        id=entry.id, fr=entry.fr, vi=entry.vi, pos=entry.pos, gender=entry.gender,
        level=entry.level, theme=entry.theme, example_fr=entry.example_fr,
        example_vi=entry.example_vi, source=entry.source,
        audio_url=audio_url_for(entry.audio_key, settings.audio_dir),
        human_audio=_human_audio(entry, settings),
        ipa=lexicon.ipa_of(entry.fr) if lexicon else None,
    )


def _human_audio(entry: VocabEntry, settings: Settings) -> HumanAudio | None:
    """The word's real recording once ``tcf audio build`` has downloaded it."""
    ref = entry.audio_ref
    url = audio_url_for(human_key(ref["url"]), settings.audio_dir) if ref else None
    if ref is None or url is None:
        return None
    return HumanAudio(url=url, author=ref["author"], licence=ref["licence"])


def learner_level(session: Session) -> str:
    rating = session.get(SkillRating, ("structures", ""))
    return level_for(rating.rating if rating else START_RATING)


@router.get("/review", response_model=list[CardOut])
def review_queue(session: SessionDep, settings: SettingsDep, limit: int = 100) -> list[CardOut]:
    now = datetime.now(UTC)
    lex = load_optional_lexicon(settings.lexicon_path)
    cards = session.scalars(
        select(VocabCard).join(VocabEntry)
        .where(VocabCard.due <= now, VocabEntry.active.is_(True))
        .order_by(VocabCard.due).limit(limit)
    )
    return [CardOut(entry=entry_out(c.entry, settings, lex), due=c.due) for c in cards]


@router.post("/review")
def post_review(body: ReviewIn, session: SessionDep) -> dict[str, datetime]:
    card = session.get(VocabCard, body.entry_id)
    if card is None:
        raise HTTPException(404, "No card for this entry")
    card.card = srs.review(card.card, body.rating, datetime.now(UTC))
    card.due = srs.due_of(card.card)
    session.add(VocabReview(entry_id=body.entry_id, rating=body.rating, day=body.day))
    session.commit()
    return {"next_due": card.due}


def pick_new_entries(session: Session, count: int, theme: str | None = None,
                     level: str | None = None) -> list[VocabEntry]:
    """Active content entries without a card: closest to ``level`` (default: the learner's
    level) first, then words of ``theme``."""
    target = LEVELS.index(level or learner_level(session))
    has_card = select(VocabCard.entry_id)
    candidates = session.scalars(
        select(VocabEntry).where(VocabEntry.active.is_(True), VocabEntry.source == "content",
                                 VocabEntry.id.not_in(has_card))
    ).all()
    candidates = sorted(
        candidates,
        key=lambda e: (abs(LEVELS.index(e.level) - target), e.theme != theme, e.theme, e.id),
    )
    return list(candidates[:count])


@router.post("/learn", response_model=list[EntryOut])
def learn(body: LearnIn, session: SessionDep, settings: SettingsDep) -> list[EntryOut]:
    if body.entry_ids:
        found = {e.id: e for e in session.scalars(
            select(VocabEntry).where(VocabEntry.id.in_(body.entry_ids),
                                     VocabEntry.active.is_(True)))}
        entries = [found[i] for i in body.entry_ids if i in found][: body.count]
    else:
        entries = pick_new_entries(session, body.count)
    for entry in entries:
        ensure_card(session, entry.id)
    session.commit()
    lex = load_optional_lexicon(settings.lexicon_path)
    return [entry_out(e, settings, lex) for e in entries]


@router.get("/entries", response_model=EntryPage)
def list_entries(
    session: SessionDep, settings: SettingsDep, q: str | None = None, theme: str | None = None,
    level: str | None = None, source: Literal["content", "personal"] | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
) -> EntryPage:
    stmt = select(VocabEntry).where(VocabEntry.active.is_(True))
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(VocabEntry.fr.ilike(pattern), VocabEntry.vi.ilike(pattern)))
    if theme:
        stmt = stmt.where(VocabEntry.theme == theme)
    if level:
        stmt = stmt.where(VocabEntry.level == level)
    if source:
        stmt = stmt.where(VocabEntry.source == source)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(VocabEntry.fr, VocabEntry.id).offset((page - 1) * 50).limit(50))
    lex = load_optional_lexicon(settings.lexicon_path)
    return EntryPage(total=total, items=[entry_out(e, settings, lex) for e in rows])


def _clean_cell(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(text.replace("\t", " ").splitlines()).strip()


def format_vocab_export(
    rows: Sequence[tuple[VocabEntry, str | None]], fmt: Literal["tsv", "csv"]
) -> str:
    """Format vocabulary rows as Anki-ready TSV or UTF-8 CSV (with Excel BOM)."""
    if fmt == "tsv":
        lines: list[str] = []
        for entry, ipa in rows:
            front = f"{entry.fr} /{ipa}/" if ipa else entry.fr
            back = f"{entry.vi} — {entry.example_fr}" if entry.example_fr else entry.vi
            theme_tag = "_".join(entry.theme.split())
            tags = f"tcf {entry.level} {theme_tag}"
            lines.append("\t".join((_clean_cell(front), _clean_cell(back), tags)))
        return "\n".join(lines) + ("\n" if lines else "")

    buf = io.StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["fr", "ipa", "vi", "pos", "gender", "level", "theme",
                     "example_fr", "example_vi"])
    for entry, ipa in rows:
        writer.writerow([
            entry.fr, ipa or "", entry.vi, entry.pos, entry.gender or "",
            entry.level, entry.theme, entry.example_fr or "", entry.example_vi or "",
        ])
    return buf.getvalue()


@router.get("/export")
def export_vocab(
    session: SessionDep,
    settings: SettingsDep,
    format: Literal["tsv", "csv"] = "tsv",
    source: Literal["content", "personal"] | None = None,
) -> Response:
    stmt = select(VocabEntry).where(VocabEntry.active.is_(True))
    if source is not None:
        stmt = stmt.where(VocabEntry.source == source)
    entries = list(session.scalars(
        stmt.order_by(VocabEntry.level, VocabEntry.theme, VocabEntry.fr, VocabEntry.id)
    ))
    lex = load_optional_lexicon(settings.lexicon_path)
    rows = [(e, lex.ipa_of(e.fr) if lex else None) for e in entries]
    body = format_vocab_export(rows, format)
    media = (
        "text/tab-separated-values; charset=utf-8"
        if format == "tsv"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=body,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="tcf-vocab.{format}"'},
    )


@router.get("/lookup", response_model=list[EntryOut])
def lookup(word: str, session: SessionDep, settings: SettingsDep) -> list[EntryOut]:
    lex = load_optional_lexicon(settings.lexicon_path)
    return [entry_out(e, settings, lex) for e in find_entries(session, word, lexicon=lex)]


@router.get("/lexicon", response_model=LexiconInfoOut | None)
def lexicon_lookup(word: str, settings: SettingsDep) -> LexiconInfoOut | None:
    return lexicon_info_out(word, load_optional_lexicon(settings.lexicon_path))


def _cached_vocab_audio_key(text: str, settings: Settings) -> str | None:
    key = audio_key(VOCAB_VOICE, text)
    return key if (settings.audio_dir / f"{key}.wav").is_file() else None


def _personal(session: Session, entry_id: str) -> VocabEntry:
    entry = session.get(VocabEntry, entry_id)
    if entry is None or entry.source != "personal":
        raise HTTPException(404, "Personal word not found")
    return entry


@router.post("/personal", response_model=EntryOut, status_code=201)
def add_personal(body: PersonalIn, session: SessionDep, settings: SettingsDep) -> EntryOut:
    lex = load_optional_lexicon(settings.lexicon_path)
    fr = body.fr.strip()
    info = lexicon_info_out(fr, lex)
    pos = info.pos if info and info.pos else "other"
    gender = info.gender if info and info.gender in ("m", "f") else None
    level = info.level if info and info.level in LEVELS else learner_level(session)
    entry = VocabEntry(
        id=f"pv-{uuid.uuid4()}", fr=fr, vi=body.vi.strip(), pos=pos,
        gender=gender, level=level, theme="personnel",
        example_fr=body.example_fr, example_vi=None, source="personal", active=True,
        audio_key=_cached_vocab_audio_key(fr, settings),
    )
    session.add(entry)
    session.flush()
    ensure_card(session, entry.id)
    session.commit()
    return entry_out(entry, settings, lex)


@router.patch("/personal/{entry_id}", response_model=EntryOut)
def edit_personal(
    entry_id: str, body: PersonalPatch, session: SessionDep, settings: SettingsDep
) -> EntryOut:
    entry = _personal(session, entry_id)
    updates = body.model_dump(exclude_unset=True)
    old_fr = entry.fr
    for key, value in updates.items():
        setattr(entry, key, value.strip() if isinstance(value, str) else value)
    if entry.fr != old_fr:
        entry.audio_key = _cached_vocab_audio_key(entry.fr, settings)
    session.commit()
    lex = load_optional_lexicon(settings.lexicon_path)
    return entry_out(entry, settings, lex)


@router.post("/personal/{entry_id}/audio", response_model=EntryOut)
def generate_personal_audio(
    entry_id: str, session: SessionDep, settings: SettingsDep
) -> EntryOut:
    entry = _personal(session, entry_id)
    cached = _cached_vocab_audio_key(entry.fr, settings)
    if cached is not None:
        entry.audio_key = cached
        session.commit()
        return entry_out(entry, settings, load_optional_lexicon(settings.lexicon_path))
    if not piper_voice_ready(settings.voices_dir):
        raise HTTPException(
            503, "Chưa có mô hình giọng đọc Piper (chạy tcf voices download)."
        )
    try:
        ensure_vocab_audio(entry, PiperSynthesizer(settings.voices_dir), settings.audio_dir)
    except (RuntimeError, OSError) as exc:
        raise HTTPException(503, "Không tạo được âm thanh Piper.") from exc
    session.commit()
    return entry_out(entry, settings, load_optional_lexicon(settings.lexicon_path))


@router.delete("/personal/{entry_id}", status_code=204)
def delete_personal(entry_id: str, session: SessionDep) -> Response:
    entry = _personal(session, entry_id)
    session.query(VocabReview).filter(VocabReview.entry_id == entry_id).delete()
    session.query(VocabCard).filter(VocabCard.entry_id == entry_id).delete()
    session.delete(entry)
    session.commit()
    return Response(status_code=204)


KNOWN_STABILITY_DAYS = 21.0


class ThemeOut(BaseModel):
    theme: str
    level: str
    total: int
    learned: int
    known: int


@router.get("/themes", response_model=list[ThemeOut])
def vocab_themes(session: SessionDep) -> list[ThemeOut]:
    """Content words per theme and level: how many have a card, and how many are known
    (memory stability of at least three weeks)."""
    cards = {c.entry_id: c.card for c in session.scalars(select(VocabCard))}
    rows: dict[tuple[str, str], ThemeOut] = {}
    for entry in session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True),
                                                          VocabEntry.source == "content")):
        row = rows.setdefault((entry.level, entry.theme),
                              ThemeOut(theme=entry.theme, level=entry.level, total=0,
                                       learned=0, known=0))
        row.total += 1
        card = cards.get(entry.id)
        if card is not None:
            row.learned += 1
            if (card.get("stability") or 0) >= KNOWN_STABILITY_DAYS:
                row.known += 1
    return [rows[k] for k in sorted(rows, key=lambda k: (LEVELS.index(k[0]), k[1]))]

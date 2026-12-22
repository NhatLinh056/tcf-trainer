"""Dictation: list, detail (text hidden) and sentence checking."""

import re
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.urls import audio_url_for
from tcf.config import Settings, get_settings
from tcf.content.models import Dictation
from tcf.content.pool import practice_filter
from tcf.db import get_session
from tcf.dictation.cloze import build_cloze, grade_cloze
from tcf.dictation.models import DictationAttempt
from tcf.dictation.scoring import SentenceScore, score_sentence
from tcf.profile.service import get_profile
from tcf.sources.lexicon import load_optional_lexicon
from tcf.vocab.service import ensure_card, find_entries

router = APIRouter(tags=["dictation"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class DictationSummary(BaseModel):
    id: str
    title: str
    level: str
    topic: str
    sentence_count: int


class SpeakerCredit(BaseModel):
    author: str
    licence: str


class DictationDetail(DictationSummary):
    audio_urls: list[str | None]
    speakers: list[SpeakerCredit] = []  # real people whose recordings are played
    done_indices: list[int] = []


class CheckIn(BaseModel):
    typed: str
    day: date
    reveal: bool = False


class Mark(BaseModel):
    """What the learner typed, judged word by word, without the expected word."""

    typed: str | None
    status: Literal["correct", "wrong", "extra", "missing"]


class CheckOut(BaseModel):
    """Until the sentence is right or revealed, ``score`` and ``expected`` are null; then
    ``score`` is that of the first check (what was typed before any correction)."""

    marks: list[Mark]
    perfect: bool
    score: SentenceScore | None
    expected: str | None
    added_entry_ids: list[str]


class ClozePart(BaseModel):
    kind: Literal["text", "blank"]
    text: str | None = None
    index: int | None = None
    length: int | None = None
    first_letter: str | None = None


class ClozePromptOut(BaseModel):
    parts: list[ClozePart]
    blank_count: int


class ClozeCheckIn(BaseModel):
    answers: list[str]
    day: date
    reveal: bool = False


class ClozeBlankResult(BaseModel):
    index: int
    typed: str
    correct: bool
    expected: str | None = None


class ClozeCheckOut(BaseModel):
    results: list[ClozeBlankResult]
    perfect: bool
    accuracy: float | None
    expected: str | None
    added_entry_ids: list[str]


def _get(session: Session, dictation_id: str) -> Dictation:
    dictation = session.get(Dictation, dictation_id)
    if dictation is None or not dictation.active:
        raise HTTPException(404, "Dictation not found")
    return dictation


def _summary(d: Dictation) -> DictationSummary:
    return DictationSummary(id=d.id, title=d.title, level=d.level, topic=d.topic,
                            sentence_count=len(d.sentences))


@router.get("/dictations", response_model=list[DictationSummary])
def list_dictations(session: SessionDep, level: str | None = None) -> list[DictationSummary]:
    stmt = select(Dictation).where(practice_filter(Dictation)).order_by(Dictation.id)
    if level:
        stmt = stmt.where(Dictation.level == level)
    return [_summary(d) for d in session.scalars(stmt)]


@router.get("/dictations/{dictation_id}", response_model=DictationDetail)
def get_dictation(
    dictation_id: str, session: SessionDep, settings: SettingsDep, day: date | None = None
) -> DictationDetail:
    d = _get(session, dictation_id)
    keys = d.audio_keys if len(d.audio_keys) == len(d.sentences) else [None] * len(d.sentences)
    speakers = {(r["author"], r["licence"]): None for r in d.audio_refs or []}
    done_indices: list[int] = []
    if day is not None:
        done_indices = sorted(
            set(
                session.scalars(
                    select(DictationAttempt.sentence_index).where(
                        DictationAttempt.dictation_id == d.id,
                        DictationAttempt.day == day,
                        DictationAttempt.final.is_(True),
                    )
                )
            )
        )
    return DictationDetail(**_summary(d).model_dump(),
                           audio_urls=[audio_url_for(k, settings.audio_dir) for k in keys],
                           speakers=[SpeakerCredit(author=a, licence=lic) for a, lic in speakers],
                           done_indices=done_indices)


_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|['’-])*")


def first_letters(sentence: str) -> str:
    """Each word as its first letter followed by up to six underscores."""
    return _WORD.sub(lambda m: m[0][0] + "_" * min(len(m[0]) - 1, 6), sentence)


@router.get("/dictations/{dictation_id}/sentences/{index}/hint")
def sentence_hint(dictation_id: str, index: int, session: SessionDep) -> dict[str, str]:
    d = _get(session, dictation_id)
    if not 0 <= index < len(d.sentences):
        raise HTTPException(404, "Sentence not found")
    return {"hint": first_letters(d.sentences[index])}


def _open_attempt(session: Session, dictation_id: str, index: int,
                  day: date) -> DictationAttempt | None:
    return session.scalars(
        select(DictationAttempt).where(
            DictationAttempt.dictation_id == dictation_id,
            DictationAttempt.sentence_index == index, DictationAttempt.day == day,
            DictationAttempt.final.is_(False),
        ).order_by(DictationAttempt.id.desc())
    ).first()


@router.post("/dictations/{dictation_id}/sentences/{index}/check", response_model=CheckOut)
def check_sentence(
    dictation_id: str, index: int, body: CheckIn, session: SessionDep, settings: SettingsDep
) -> CheckOut:
    """Judge a typed sentence. The first check of a try is its score; the learner then
    corrects and checks again until it is right, or reveals the answer."""
    d = _get(session, dictation_id)
    if not 0 <= index < len(d.sentences):
        raise HTTPException(404, "Sentence not found")
    profile = get_profile(session)
    expected = d.sentences[index]

    def judge(typed: str) -> SentenceScore:
        return score_sentence(expected, typed, profile.ignore_punct, profile.ignore_accents)

    score = judge(body.typed)
    attempt = _open_attempt(session, d.id, index, body.day)
    if attempt is None:
        attempt = DictationAttempt(dictation_id=d.id, sentence_index=index, typed=body.typed,
                                   accuracy=score.accuracy, day=body.day, checks=1,
                                   revealed=False, final=False)
        session.add(attempt)
    else:
        attempt.checks += 1

    perfect = score.accuracy == 1.0
    added: list[str] = []
    first = judge(attempt.typed)
    if perfect or body.reveal:
        attempt.final = True
        attempt.revealed = not perfect
        lexicon = load_optional_lexicon(settings.lexicon_path)
        for token in first.tokens:
            if token.status in ("wrong", "missing") and token.expected:
                for entry in find_entries(session, token.expected, lexicon=lexicon):
                    if entry.id not in added and ensure_card(session, entry.id):
                        added.append(entry.id)
    session.commit()

    marks = [Mark(typed=t.typed, status=t.status) for t in score.tokens]
    if not attempt.final:
        return CheckOut(marks=marks, perfect=False, score=None, expected=None,
                        added_entry_ids=[])
    return CheckOut(marks=marks, perfect=perfect, score=first, expected=expected,
                    added_entry_ids=added)


@router.get("/dictations/{dictation_id}/sentences/{index}/cloze", response_model=ClozePromptOut)
def get_cloze(
    dictation_id: str, index: int, session: SessionDep, hint: bool = False
) -> ClozePromptOut:
    d = _get(session, dictation_id)
    if not 0 <= index < len(d.sentences):
        raise HTTPException(404, "Sentence not found")
    spec = build_cloze(d.sentences[index], seed=f"{d.id}:{index}", level=d.level)
    parts: list[ClozePart] = []
    for seg in spec.segments:
        if seg.kind == "text":
            parts.append(ClozePart(kind="text", text=seg.text))
        else:
            parts.append(
                ClozePart(
                    kind="blank",
                    index=seg.index,
                    length=len(seg.expected),
                    first_letter=seg.expected[0] if hint and seg.expected else None,
                )
            )
    return ClozePromptOut(parts=parts, blank_count=len(spec.answers))


@router.post(
    "/dictations/{dictation_id}/sentences/{index}/cloze/check",
    response_model=ClozeCheckOut,
)
def check_cloze(
    dictation_id: str,
    index: int,
    body: ClozeCheckIn,
    session: SessionDep,
    settings: SettingsDep,
) -> ClozeCheckOut:
    d = _get(session, dictation_id)
    if not 0 <= index < len(d.sentences):
        raise HTTPException(404, "Sentence not found")
    profile = get_profile(session)
    expected = d.sentences[index]
    spec = build_cloze(expected, seed=f"{d.id}:{index}", level=d.level)
    blank_results, accuracy = grade_cloze(spec, body.answers, profile.ignore_accents)

    serialized = " | ".join(r[1] for r in blank_results)
    attempt = _open_attempt(session, d.id, index, body.day)
    if attempt is None:
        attempt = DictationAttempt(
            dictation_id=d.id,
            sentence_index=index,
            typed=serialized,
            accuracy=accuracy,
            day=body.day,
            checks=1,
            revealed=False,
            final=False,
        )
        session.add(attempt)
    else:
        attempt.checks += 1

    perfect = accuracy == 1.0
    added: list[str] = []
    first_accuracy = attempt.accuracy
    if perfect or body.reveal:
        attempt.final = True
        attempt.revealed = not perfect
        first_parts = attempt.typed.split(" | ") if attempt.typed else []
        first_results, first_accuracy = grade_cloze(spec, first_parts, profile.ignore_accents)
        lexicon = load_optional_lexicon(settings.lexicon_path)
        for _idx, _typed, word, ok in first_results:
            if not ok and word:
                for entry in find_entries(session, word, lexicon=lexicon):
                    if entry.id not in added and ensure_card(session, entry.id):
                        added.append(entry.id)
    session.commit()

    out_results = [
        ClozeBlankResult(
            index=idx,
            typed=typed,
            correct=ok,
            expected=word if attempt.final else None,
        )
        for idx, typed, word, ok in blank_results
    ]
    if not attempt.final:
        return ClozeCheckOut(
            results=out_results,
            perfect=False,
            accuracy=None,
            expected=None,
            added_entry_ids=[],
        )
    return ClozeCheckOut(
        results=out_results,
        perfect=perfect,
        accuracy=first_accuracy,
        expected=expected,
        added_entry_ids=added,
    )

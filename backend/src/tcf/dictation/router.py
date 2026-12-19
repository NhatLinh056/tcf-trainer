"""Dictation: list, detail (text hidden) and sentence checking."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.urls import audio_url_for
from tcf.config import Settings, get_settings
from tcf.content.models import Dictation
from tcf.content.pool import practice_filter
from tcf.db import get_session
from tcf.dictation.models import DictationAttempt
from tcf.dictation.scoring import SentenceScore, score_sentence
from tcf.profile.service import get_profile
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


class DictationDetail(DictationSummary):
    audio_urls: list[str | None]


class CheckIn(BaseModel):
    typed: str
    day: date


class CheckOut(BaseModel):
    score: SentenceScore
    expected: str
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
def get_dictation(dictation_id: str, session: SessionDep, settings: SettingsDep) -> DictationDetail:
    d = _get(session, dictation_id)
    keys = d.audio_keys if len(d.audio_keys) == len(d.sentences) else [None] * len(d.sentences)
    return DictationDetail(**_summary(d).model_dump(),
                           audio_urls=[audio_url_for(k, settings.audio_dir) for k in keys])


@router.post("/dictations/{dictation_id}/sentences/{index}/check", response_model=CheckOut)
def check_sentence(dictation_id: str, index: int, body: CheckIn, session: SessionDep) -> CheckOut:
    d = _get(session, dictation_id)
    if not 0 <= index < len(d.sentences):
        raise HTTPException(404, "Sentence not found")
    profile = get_profile(session)
    expected = d.sentences[index]
    score = score_sentence(expected, body.typed, profile.ignore_punct, profile.ignore_accents)

    added: list[str] = []
    for token in score.tokens:
        if token.status in ("wrong", "missing") and token.expected:
            for entry in find_entries(session, token.expected):
                if entry.id not in added and ensure_card(session, entry.id):
                    added.append(entry.id)

    session.add(DictationAttempt(dictation_id=d.id, sentence_index=index, typed=body.typed,
                                 accuracy=score.accuracy, day=body.day))
    session.commit()
    return CheckOut(score=score, expected=expected, added_entry_ids=added)

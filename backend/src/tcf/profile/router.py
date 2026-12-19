"""Learner settings and the placement test."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tcf.content.router import coverage
from tcf.db import get_session
from tcf.practice.service import SECTIONS, get_rating
from tcf.profile.models import Profile
from tcf.profile.placement import placement_question_ids
from tcf.profile.service import get_profile
from tcf.rating import level_for

router = APIRouter(tags=["profile"])
SessionDep = Annotated[Session, Depends(get_session)]
TargetLevel = Literal["A2", "B1", "B2", "C1"]
THIN_THRESHOLD = 20


class ProfileIn(BaseModel):
    target_level: TargetLevel
    exam_date: date | None
    daily_minutes: int = Field(ge=15, le=240)
    ignore_punct: bool
    ignore_accents: bool


class ProfileOut(ProfileIn):
    placement_done: bool
    thin_sections: list[str]


class DayIn(BaseModel):
    day: date


def thin_sections(session: Session, target_level: str) -> list[str]:
    """Sections with fewer than 20 active items at the target level."""
    cov = coverage(session)
    return [s for s in ("listening", "structures", "reading", "dictation")
            if cov.get(s, {}).get(target_level, 0) < THIN_THRESHOLD]


def _out(session: Session, profile: Profile) -> ProfileOut:
    return ProfileOut(
        target_level=profile.target_level,
        exam_date=profile.exam_date, daily_minutes=profile.daily_minutes,
        ignore_punct=profile.ignore_punct, ignore_accents=profile.ignore_accents,
        placement_done=profile.placement_done,
        thin_sections=thin_sections(session, profile.target_level),
    )


@router.get("/profile", response_model=ProfileOut)
def read_profile(session: SessionDep) -> ProfileOut:
    profile = get_profile(session)
    session.commit()
    return _out(session, profile)


@router.put("/profile", response_model=ProfileOut)
def update_profile(body: ProfileIn, session: SessionDep) -> ProfileOut:
    profile = get_profile(session)
    for key, value in body.model_dump().items():
        setattr(profile, key, value)
    session.commit()
    return _out(session, profile)


@router.get("/placement")
def get_placement(session: SessionDep) -> dict[str, list[str]]:
    return {"question_ids": placement_question_ids(session)}


@router.post("/placement/complete")
def complete_placement(body: DayIn, session: SessionDep) -> dict[str, Any]:
    profile = get_profile(session)
    profile.placement_done = True
    result = {}
    for section in SECTIONS:
        rating = get_rating(session, section).rating
        result[section] = {"rating": round(rating, 1), "level": level_for(rating)}
    session.commit()
    return result

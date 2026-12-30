"""Learner settings and the placement test."""

from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from tcf.config import Settings, get_settings
from tcf.content.router import coverage
from tcf.db import get_session
from tcf.planner.service import refresh_plan, resize_plan
from tcf.practice.service import SECTIONS, get_rating
from tcf.profile.models import Profile
from tcf.profile.placement import placement_question_ids, set_level
from tcf.profile.service import get_profile
from tcf.rating import level_for

router = APIRouter(tags=["profile"])
SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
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


class LevelIn(DayIn):
    level: Literal["A1", "A2", "B1", "B2", "C1"]


class SectionLevel(BaseModel):
    rating: float
    level: str


class LevelOut(BaseModel):
    levels: dict[str, SectionLevel]
    backup_file: str | None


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
def update_profile(
    body: ProfileIn, session: SessionDep, day: date | None = None
) -> ProfileOut:
    """Save the settings. With ``day``, a new number of minutes also resizes that day's plan."""
    profile = get_profile(session)
    resize = day is not None and body.daily_minutes != profile.daily_minutes
    for key, value in body.model_dump().items():
        setattr(profile, key, value)
    if day is not None and resize:
        resize_plan(session, day)
    session.commit()
    return _out(session, profile)


@router.get("/placement")
def get_placement(session: SessionDep) -> dict[str, list[str]]:
    return {"question_ids": placement_question_ids(session)}


def _section_levels(session: Session) -> dict[str, dict[str, Any]]:
    result = {}
    for section in SECTIONS:
        rating = get_rating(session, section).rating
        result[section] = {"rating": round(rating, 1), "level": level_for(rating)}
    return result


def _save_backup(session: Session, settings: Settings, day: date) -> str:
    """Write a backup to data/backups and return its file name."""
    from tcf.backup.router import export_backup

    folder = settings.data_dir / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"tcf-backup-{day.isoformat()}-{datetime.now().strftime('%H%M%S')}.json"
    (folder / name).write_text(export_backup(session).model_dump_json(indent=2), encoding="utf-8")
    return name


@router.post("/placement/complete")
def complete_placement(body: DayIn, session: SessionDep) -> dict[str, Any]:
    get_profile(session).placement_done = True
    result = _section_levels(session)
    refresh_plan(session, body.day)
    session.commit()
    return result


@router.post("/placement/level", response_model=LevelOut)
def choose_level(body: LevelIn, session: SessionDep, settings: SettingsDep) -> dict[str, Any]:
    """Start from a level the learner chooses, without the test. A learner who already has
    a level gets a backup first, because the current ratings are replaced."""
    profile = get_profile(session)
    backup_file = _save_backup(session, settings, body.day) if profile.placement_done else None
    set_level(session, body.level)
    profile.placement_done = True
    refresh_plan(session, body.day)
    session.commit()
    return {"levels": _section_levels(session), "backup_file": backup_file}


@router.post("/placement/restart")
def restart_placement(body: DayIn, session: SessionDep, settings: SettingsDep) -> dict[str, str]:
    """Save a backup to data/backups, then reopen the placement test. Progress is kept: the
    new answers move the ratings from where they are."""
    name = _save_backup(session, settings, body.day)
    get_profile(session).placement_done = False
    session.commit()
    return {"backup_file": name}

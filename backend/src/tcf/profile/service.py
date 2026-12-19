"""Access to the single learner profile."""

from sqlalchemy.orm import Session

from tcf.profile.models import Profile


def get_profile(session: Session) -> Profile:
    profile = session.get(Profile, 1)
    if profile is None:
        profile = Profile(id=1, target_level="B1", daily_minutes=60, ignore_punct=True,
                          ignore_accents=False, placement_done=False)
        session.add(profile)
        session.flush()
    return profile

"""Thin wrapper over the FSRS scheduler; cards are stored as ``Card.to_dict()``."""

from datetime import datetime
from typing import Any, cast

from fsrs import Card, Rating, Scheduler

_scheduler = Scheduler()


def new_card(now: datetime) -> dict[str, Any]:
    return cast(dict[str, Any], Card(due=now).to_dict())


def review(card: dict[str, Any], rating: int, now: datetime) -> dict[str, Any]:
    """Apply one review: 1 = Again, 2 = Hard, 3 = Good, 4 = Easy."""
    current = Card.from_dict(cast(Any, card))
    updated, _log = _scheduler.review_card(current, Rating(rating), now)
    return cast(dict[str, Any], updated.to_dict())


def due_of(card: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(card["due"])

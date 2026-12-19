"""Vocabulary lookups and card creation shared by several features."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import VocabEntry
from tcf.text import normalize_word, strip_article
from tcf.vocab import srs
from tcf.vocab.models import VocabCard


def lookup_key(word: str) -> str:
    return strip_article(normalize_word(word))


def find_entries(session: Session, word: str) -> list[VocabEntry]:
    """Active entries whose French form (without article) equals ``word``."""
    key = lookup_key(word)
    if not key:
        return []
    candidates = session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True)))
    return [e for e in candidates if lookup_key(e.fr) == key]


def ensure_card(session: Session, entry_id: str, now: datetime | None = None) -> bool:
    """Create a review card for the entry if it has none; return True if one was created."""
    if session.get(VocabCard, entry_id) is not None:
        return False
    moment = now or datetime.now(UTC)
    card = srs.new_card(moment)
    session.add(VocabCard(entry_id=entry_id, card=card, due=srs.due_of(card)))
    return True

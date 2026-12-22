"""Vocabulary lookups and card creation shared by several features."""

import re
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.content.models import VocabEntry
from tcf.sources.lexicon import Lexicon
from tcf.text import normalize_word, strip_article, strip_elision
from tcf.vocab import srs
from tcf.vocab.models import VocabCard

_REFLEXIVE = re.compile(r"^(?:se |s')")


def lookup_key(word: str) -> str:
    return strip_article(normalize_word(word))


def match_entries(
    candidates: Sequence[VocabEntry], word: str, lexicon: Lexicon | None = None
) -> list[VocabEntry]:
    """Match ``word`` against active entries: exact, elision-stripped, then lemmatized."""
    norm = normalize_word(word)
    key = strip_article(norm)
    if not key:
        return []
    matches = [e for e in candidates if lookup_key(e.fr) == key]
    if matches:
        return matches
    elided = strip_elision(norm)
    if elided and elided != key:
        matches = [e for e in candidates if lookup_key(e.fr) == elided]
        if matches:
            return matches
    if lexicon is not None:
        lemmas: list[str] = []
        for probe in (norm, key, elided):
            if not probe:
                continue
            lemma = lexicon.lemma_of(probe)
            if lemma and lemma not in lemmas:
                lemmas.append(lemma)
        for lemma in lemmas:
            matches = [e for e in candidates if lookup_key(e.fr) == lemma]
            if matches:
                return matches
        for lemma in lemmas:
            matches = [
                e for e in candidates if _REFLEXIVE.sub("", lookup_key(e.fr), count=1) == lemma
            ]
            if matches:
                return matches
    return []


def find_entries(
    session: Session, word: str, lexicon: Lexicon | None = None
) -> list[VocabEntry]:
    """Active entries whose French form (without article) matches ``word``."""
    norm = normalize_word(word)
    if not strip_article(norm):
        return []
    candidates = list(session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True))))
    return match_entries(candidates, word, lexicon=lexicon)


def ensure_card(session: Session, entry_id: str, now: datetime | None = None) -> bool:
    """Create a review card for the entry if it has none; return True if one was created."""
    if session.get(VocabCard, entry_id) is not None:
        return False
    moment = now or datetime.now(UTC)
    card = srs.new_card(moment)
    session.add(VocabCard(entry_id=entry_id, card=card, due=srs.due_of(card)))
    return True

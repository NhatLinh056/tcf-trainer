"""Deterministic listening-cloze generator and grader built on existing dictation audio."""

import random
import re
from dataclasses import dataclass

from tcf.text import normalize_word, strip_accents

_ELISION_PREFIX = re.compile(
    r"^(?:lorsqu|puisqu|jusqu|quelqu|qu|[ldnsjcmt])['’]", re.IGNORECASE
)
_TOKEN_RE = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")

_PRIORITY_WORDS = frozenset({
    "mais", "cependant", "pourtant", "malgré", "donc", "car", "puisque", "parce",
    "depuis", "pendant", "avant", "après", "sans", "chez", "vers", "contre", "entre",
    "jamais", "plus", "rien", "personne", "aucun", "aucune", "plusieurs", "chaque",
    "quelques", "trop", "moins", "davantage", "presque", "bientôt", "toujours", "déjà",
    "souvent", "parfois", "tard", "tôt", "demain", "hier", "aujourd", "encore",
    "alors", "enfin", "ainsi", "toutefois", "néanmoins", "sinon", "mieux", "pire",
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche",
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
    "septembre", "octobre", "novembre", "décembre",
    "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
    "onze", "douze", "treize", "quatorze", "quinze", "vingt", "trente", "quarante",
    "cinquante", "soixante", "cent", "mille",
})

_STOPWORDS = frozenset({
    "le", "la", "les", "un", "une", "de", "du", "des", "et", "à", "en", "ou", "au",
    "aux", "ce", "cet", "cette", "ces", "je", "tu", "il", "elle", "on", "nous", "vous",
    "ils", "elles", "se", "me", "te", "ne", "pas", "est", "sont", "ai", "as", "a",
    "mon", "ton", "son", "ma", "ta", "sa", "mes", "tes", "ses", "qui", "que", "pour",
    "par", "sur", "sous", "dans", "avec", "ni", "si", "y", "ça",
})


@dataclass(frozen=True)
class ClozeSegment:
    """One display piece of a cloze prompt: static text or a blank word."""

    kind: str  # "text" | "blank"
    text: str = ""
    index: int | None = None
    expected: str = ""


@dataclass(frozen=True)
class ClozeSpec:
    segments: list[ClozeSegment]
    answers: list[str]


def _blank_count(word_count: int, level: str) -> int:
    if word_count <= 1:
        return min(1, word_count)
    if word_count < 8:
        return 2
    if word_count >= 18 and level in ("B2", "C1"):
        return 4
    return 3


def _score_word(word: str, position: int) -> float:
    low = word.lower()
    if low in _PRIORITY_WORDS:
        return 3.0
    if low in _STOPWORDS or len(low) <= 2:
        return 0.1
    score = 1.0 if len(low) >= 4 else 0.5
    if len(low) >= 7:
        score += 0.4
    if position > 0 and word[0].isupper():
        score -= 0.7  # likely a proper noun mid-sentence
    return max(0.05, score)


def build_cloze(sentence: str, seed: str, level: str = "B1") -> ClozeSpec:
    """Split ``sentence`` into static spans and deterministic blanks."""
    matches: list[tuple[int, int, str]] = []
    for m in _TOKEN_RE.finditer(sentence):
        start, end = m.start(), m.end()
        raw = m.group(0)
        elision = _ELISION_PREFIX.match(raw)
        if elision and elision.end() < len(raw):
            start += elision.end()
            raw = raw[elision.end():]
        matches.append((start, end, raw))

    target = _blank_count(len(matches), level)
    rng = random.Random(seed)
    ranked = sorted(
        range(len(matches)),
        key=lambda i: (_score_word(matches[i][2], i), rng.random()),
        reverse=True,
    )
    chosen: list[int] = []
    for idx in ranked:
        if len(chosen) >= target:
            break
        if all(abs(idx - other) > 1 for other in chosen):
            chosen.append(idx)
    if len(chosen) < target:
        for idx in ranked:
            if len(chosen) >= target:
                break
            if idx not in chosen:
                chosen.append(idx)
    chosen_set = set(sorted(chosen))

    segments: list[ClozeSegment] = []
    answers: list[str] = []
    cursor = 0
    for word_idx, (start, end, raw) in enumerate(matches):
        if word_idx not in chosen_set:
            continue
        if start > cursor:
            segments.append(ClozeSegment(kind="text", text=sentence[cursor:start]))
        blank_idx = len(answers)
        answers.append(raw)
        segments.append(ClozeSegment(kind="blank", index=blank_idx, expected=raw))
        cursor = end
    if cursor < len(sentence):
        segments.append(ClozeSegment(kind="text", text=sentence[cursor:]))
    return ClozeSpec(segments=segments, answers=answers)


def grade_cloze(
    spec: ClozeSpec, submitted: list[str], ignore_accents: bool
) -> tuple[list[tuple[int, str, str, bool]], float]:
    """Compare submitted blanks to ``spec.answers`` and return per-blank results + accuracy."""
    def norm(value: str) -> str:
        word = normalize_word(value)
        return strip_accents(word) if ignore_accents else word

    results: list[tuple[int, str, str, bool]] = []
    correct_count = 0
    for idx, expected in enumerate(spec.answers):
        typed = submitted[idx].strip() if idx < len(submitted) else ""
        ok = bool(typed) and norm(typed) == norm(expected)
        if ok:
            correct_count += 1
        results.append((idx, typed, expected, ok))
    accuracy = 1.0 if not spec.answers else round(correct_count / len(spec.answers), 4)
    return results, accuracy

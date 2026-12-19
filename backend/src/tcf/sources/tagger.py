"""Estimate the CEFR level of a French text from its vocabulary and grammar.

A text is at level L when at least ``coverage`` (95 % by default, the usual
threshold for understanding a text without help) of its known words are at
level L or below. Numbers, names (capitalised words inside a sentence) and
words missing from the lexicon are left out and reported. Two or more distinct
advanced structures raise the level by one.
"""

import re
from dataclasses import dataclass, field

from tcf.content.importer import Pack
from tcf.content.schemas import DictationItem, ListeningItem, ReadingItem
from tcf.sources.lexicon import LEVELS, Lexicon

_TOKEN = re.compile(r"[^\W\d_][\w'’-]*|\d+|[.!?]")
_ELISIONS = {"l": "le", "d": "de", "j": "je", "qu": "que", "n": "ne", "s": "se", "c": "ce",
             "m": "me", "t": "te", "jusqu": "jusque", "lorsqu": "lorsque", "puisqu": "puisque"}
NUMBER_WORDS = frozenset((
    "zéro", "un", "une", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
    "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "vingt", "vingts",
    "trente", "quarante", "cinquante", "soixante", "cent", "cents", "mille", "et",
))
GRAMMAR_PATTERNS = {
    "subjonctif": r"\b(?:il faut qu|bien qu|pour qu|avant qu|afin qu|à condition qu|"
                  r"quoiqu|sans qu)(?:e\b|')",
    "plus-que-parfait": r"\b(?:avais|avait|avions|aviez|avaient|étais|était|étions|étiez|"
                        r"étaient)\s+\w+(?:é|ée|és|ées|i|is|ie|it|u|us|ue|ert|ort|aint)\b",
    "passé simple": r"\b(?:fut|furent|eut|eurent|\w+(?:èrent|irent|urent|âmes|îmes|âtes))\b",
    "relatif composé": r"\b(?:lequel|laquelle|lesquels|lesquelles|duquel|desquels|desquelles|"
                       r"auquel|auxquels|auxquelles)\b",
    "passif": r"\b(?:est|sont|était|étaient|sera|seront|fut|furent|a été|ont été)\s+"
              r"\w+(?:é|ée|és|ées|ite|ites|ise|ises)\s+par\b",
}


@dataclass
class TagResult:
    level: str
    coverage_by_level: dict[str, float]
    unknown: list[str] = field(default_factory=list)
    grammar_flags: list[str] = field(default_factory=list)


def _words(text: str) -> list[str]:
    """Lowercased words to look up; names and numbers dropped."""
    out: list[str] = []
    sentence_start = True
    for token in _TOKEN.findall(text):
        if token in ".!?":
            sentence_start = True
            continue
        if token.isdigit():
            sentence_start = False
            continue
        if token[0].isupper() and not sentence_start:
            continue
        sentence_start = False
        out.append(token.lower().replace("’", "'"))
    return out


def _lookup(word: str, lex: Lexicon) -> list[tuple[str, str | None]]:
    """(word, level) pairs for one token.

    Number words are A1. A token with hyphens or apostrophes is looked up part by
    part when every part is known ("est-ce", "jusqu'à", "dix-huit"), else as a
    whole ("aujourd'hui", "petit-déjeuner"); unknown parts are reported.
    """
    pieces = [p for p in re.split(r"[-']", word) if p]
    if pieces and all(p in NUMBER_WORDS for p in pieces):
        return [(word, "A1")]
    parts: list[tuple[str, str | None]] = []
    for piece in pieces:
        key = _ELISIONS.get(piece, piece) if f"{piece}'" in word else piece
        parts.append((key, lex.level_of(key)))
    if len(parts) > 1 and all(level for _, level in parts):
        return parts
    if lex.level_of(word):
        return [(word, lex.level_of(word))]
    return parts


def text_level(text: str, lex: Lexicon, coverage: float = 0.95) -> TagResult:
    levels: list[str] = []
    unknown: list[str] = []
    for word in _words(text):
        for key, level in _lookup(word, lex):
            if level is None:
                if key not in unknown:
                    unknown.append(key)
            else:
                levels.append(level)
    shares = {lvl: (sum(LEVELS.index(x) <= i for x in levels) / len(levels) if levels else 1.0)
              for i, lvl in enumerate(LEVELS)}
    level = next(lvl for lvl in LEVELS if shares[lvl] >= coverage - 1e-9)
    lowered = text.lower()
    flags = [name for name, pattern in GRAMMAR_PATTERNS.items() if re.search(pattern, lowered)]
    if len(flags) >= 2:
        level = LEVELS[min(LEVELS.index(level) + 1, len(LEVELS) - 1)]
    return TagResult(level=level, coverage_by_level=shares, unknown=unknown,
                     grammar_flags=flags)


@dataclass
class Calibration:
    n: int
    exact: int
    adjacent: int


def item_text(item: object) -> str | None:
    if isinstance(item, ListeningItem):
        return " ".join(t.text for t in item.script)
    if isinstance(item, ReadingItem):
        return item.text
    if isinstance(item, DictationItem):
        return " ".join(item.sentences)
    return None


def calibrate(packs: list[Pack], lex: Lexicon, coverage: float = 0.95) -> Calibration:
    """Agreement between ``text_level`` and the levels written in the packs."""
    result = Calibration(0, 0, 0)
    for pack in packs:
        for item in pack.items:
            text = item_text(item)
            if text is None:
                continue
            gap = abs(LEVELS.index(text_level(text, lex, coverage).level)
                      - LEVELS.index(item.level))
            result.n += 1
            result.exact += gap == 0
            result.adjacent += gap <= 1
    return result

"""French text normalisation shared by dictation scoring and vocabulary lookup."""

import re
import unicodedata

_APOSTROPHES = str.maketrans({"’": "'", "ʼ": "'", "‘": "'", "`": "'"})
_LIGATURES = str.maketrans({"œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE"})
_ARTICLE = re.compile(r"^(?:le |la |les |l'|un |une |des )")
_ELISION = re.compile(r"^(?:d'|j'|m'|t'|s'|c'|n'|qu'|jusqu'|lorsqu'|puisqu')")
PUNCTUATION = set(".,!?;:«»\"()…")
_TOKEN = re.compile(r"[\w'’ʼ‘`-]+|[.,!?;:«»\"()…]")


def normalize_word(text: str) -> str:
    """NFC, straight apostrophes, trimmed and lowercased."""
    return unicodedata.normalize("NFC", text).translate(_APOSTROPHES).strip().lower()


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.translate(_LIGATURES))
    return unicodedata.normalize(
        "NFC", "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    )


def strip_article(text: str) -> str:
    """Drop one leading article from an already normalised word: ``le congé`` → ``congé``."""
    return _ARTICLE.sub("", text, count=1)


def strip_elision(text: str) -> str:
    """Drop one leading French elision from an already normalised word."""
    return _ELISION.sub("", text, count=1)


def tokenize(text: str) -> list[str]:
    """Words (keeping inner apostrophes and hyphens) and punctuation marks, as written."""
    return _TOKEN.findall(unicodedata.normalize("NFC", text))

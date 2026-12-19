"""Word-by-word comparison of a typed sentence with the expected one."""

from difflib import SequenceMatcher
from typing import Literal

from pydantic import BaseModel

from tcf.text import PUNCTUATION, normalize_word, strip_accents, tokenize

Status = Literal["correct", "wrong", "missing", "extra"]


class TokenResult(BaseModel):
    expected: str | None
    typed: str | None
    status: Status


class SentenceScore(BaseModel):
    tokens: list[TokenResult]
    accuracy: float


def _tokens(text: str, ignore_punct: bool) -> list[str]:
    return [t for t in tokenize(text) if not (ignore_punct and t in PUNCTUATION)]


def score_sentence(
    expected: str, typed: str, ignore_punct: bool, ignore_accents: bool
) -> SentenceScore:
    exp = _tokens(expected, ignore_punct)
    got = _tokens(typed, ignore_punct)

    def key(token: str) -> str:
        word = normalize_word(token)
        return strip_accents(word) if ignore_accents else word

    matcher = SequenceMatcher(None, [key(t) for t in exp], [key(t) for t in got], autojunk=False)
    results: list[TokenResult] = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            results += [TokenResult(expected=exp[i], typed=got[j1 + n], status="correct")
                        for n, i in enumerate(range(i1, i2))]
            continue
        paired = min(i2 - i1, j2 - j1) if op == "replace" else 0
        results += [TokenResult(expected=exp[i1 + n], typed=got[j1 + n], status="wrong")
                    for n in range(paired)]
        results += [TokenResult(expected=exp[i], typed=None, status="missing")
                    for i in range(i1 + paired, i2)]
        results += [TokenResult(expected=None, typed=got[j], status="extra")
                    for j in range(j1 + paired, j2)]

    correct = sum(r.status == "correct" for r in results)
    extra = sum(r.status == "extra" for r in results)
    accuracy = 1.0 if not exp else round(correct / (len(exp) + extra), 4)
    return SentenceScore(tokens=results, accuracy=accuracy)

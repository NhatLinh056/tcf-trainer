"""``tcf check``: rules a schema cannot express.

Errors block an import in CI; warnings point at packs worth a second look.

* Questions on sourced or held-out texts must quote their ``evidence``, and the
  quote must really be in the passage or the script.
* A passage or script may be used by one item only, and a held-out exam item
  must never reuse a practice text (that would leak the exam).
* In a pack of ten or more questions, the correct option should not be the
  longest one most of the time (a test-wise learner would spot it).
"""

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from tcf.content.importer import Pack
from tcf.content.schemas import GrammarNoteItem, ListeningItem, ReadingItem, StructuresItem
from tcf.text import normalize_word

LONGEST_SHARE = 0.40
MIN_QUESTIONS_FOR_BIAS = 10
_QUOTES = str.maketrans({"«": '"', "»": '"', "“": '"', "”": '"'})


@dataclass
class CheckReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", normalize_word(text).translate(_QUOTES)).strip()


def _questions(item: Any) -> list[tuple[Any, str]]:
    """(question, text it is about) pairs for listening and reading items."""
    if isinstance(item, ListeningItem):
        return [(item, " ".join(t.text for t in item.script))]
    if isinstance(item, ReadingItem):
        return [(q, item.text) for q in item.questions]
    return []


def _check_evidence(pack: Pack, item: Any, report: CheckReport) -> None:
    needs = item.source is not None or item.split == "exam"
    for question, text in _questions(item):
        if question.evidence is None:
            if needs:
                report.errors.append(f"{pack.path}: {question.id}: evidence is required "
                                     "(sourced or exam item)")
        elif _norm(question.evidence) not in _norm(text):
            report.errors.append(f"{pack.path}: {question.id}: evidence not found in the text")


def check_packs(packs: list[Pack]) -> CheckReport:
    report = CheckReport()
    texts: dict[str, tuple[str, str]] = {}  # text hash -> (item id, split)

    prompts: dict[str, tuple[str, str]] = {}

    def grammar(qid: str, prompt: str, split: str) -> None:
        first, kind = prompts.setdefault(_norm(prompt), (qid, split))
        if first != qid and "exam" in (kind, split):
            report.errors.append(f"{qid}: same grammar prompt as {first}")

    for pack in packs:
        longest = total = 0
        for item in pack.items:
            if isinstance(item, GrammarNoteItem):
                for check in item.quick_check:
                    grammar(check.id, check.prompt, "practice")
            if isinstance(item, StructuresItem):
                grammar(item.id, item.prompt, item.split)
            if not isinstance(item, ListeningItem | ReadingItem | StructuresItem):
                continue
            if isinstance(item, ListeningItem | ReadingItem):
                _check_evidence(pack, item, report)
                text = _questions(item)[0][1]
                digest = hashlib.sha256(_norm(text).encode()).hexdigest()
                if digest in texts:
                    first_id, first_split = texts[digest]
                    if item.split == "exam" and first_split == "practice":
                        report.errors.append(f"{pack.path}: {item.id}: exam item reuses the "
                                             f"text of practice item {first_id}")
                    else:
                        report.errors.append(f"{pack.path}: {item.id}: same text as {first_id}")
                else:
                    texts[digest] = (item.id, item.split)
            questions = [item] if not isinstance(item, ReadingItem) else item.questions
            for q in questions:
                lengths = [len(o) for o in q.options]
                total += 1
                longest += lengths[q.answer] > max(
                    n for i, n in enumerate(lengths) if i != q.answer)
        if total >= MIN_QUESTIONS_FOR_BIAS and longest / total > LONGEST_SHARE:
            report.warnings.append(f"{pack.path}: correct option is the longest in "
                                   f"{longest}/{total} questions")
    return report

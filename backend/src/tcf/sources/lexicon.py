"""A form → (lemma, CEFR level, frequency) table built from Lexique 4 and FLELex.

* Lexique 4 (CC BY-SA 4.0) maps every written form to its lemma and gives
  frequencies per million words of film subtitles.
* FLELex (CC BY-NC-SA 4.0, CRF version) gives, for each lemma, its frequency in
  French-as-a-foreign-language textbooks of each CEFR level.

The level of a lemma is the first level where its FLELex frequency reaches
``FLELEX_MIN_FREQ``, or the level its Lexique frequency suggests, whichever is
lower (very frequent everyday words are easy even if textbooks list them late).
Lemmas unknown to FLELex use the Lexique level alone. The built file stays in
``data/`` (never committed) because of FLELex's non-commercial licence.

FLELex's ready-made ``level`` column (Beacco version) is not used: it puts
words like "trois" at B2.
"""

import csv
import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
# Frequency per million (Lexique, lemma) → level, for lemmas FLELex does not list.
FREQ_LEVELS = ((100.0, "A1"), (30.0, "A2"), (10.0, "B1"), (3.0, "B2"), (1.0, "C1"))
FLELEX_MIN_FREQ = 50.0  # per million; chosen by `tcf tag calibrate` on 130 labelled items
FLELEX_COLUMNS = tuple(f"freq_{lvl.lower()}" for lvl in LEVELS)


def level_from_frequency(freq: float) -> str:
    for threshold, level in FREQ_LEVELS:
        if freq >= threshold:
            return level
    return "C2"


def _lexique_rows(path: Path) -> list[tuple[str, str, float]]:
    """(form, lemma, lemma frequency) from Lexique's xlsx (inside its zip, or bare)."""
    from openpyxl import load_workbook  # dev dependency: only needed to build

    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist()
                        if n.endswith(".xlsx") and not n.startswith("__MACOSX"))
            data = io.BytesIO(z.read(name))
        workbook = load_workbook(data, read_only=True)
    else:
        workbook = load_workbook(path, read_only=True)
    sheet = workbook.worksheets[0]
    rows = sheet.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    form_i, lemma_i = header.index("1_Mot"), header.index("4_Lemme")
    word_freq_i, lemma_freq_i = header.index("10_FreqMot"), header.index("12_FreqLemme")
    best: dict[str, tuple[float, str, float]] = {}
    for row in rows:
        form, lemma = row[form_i], row[lemma_i]
        if not form or not lemma:
            continue
        form, lemma = str(form).lower(), str(lemma).lower()
        word_freq = float(str(row[word_freq_i] or 0))
        lemma_freq = float(str(row[lemma_freq_i] or 0))
        if form not in best or word_freq > best[form][0]:
            best[form] = (word_freq, lemma, lemma_freq)
    workbook.close()
    return [(form, lemma, lemma_freq) for form, (_, lemma, lemma_freq) in best.items()]


def _flelex_levels(path: Path, min_freq: float) -> dict[str, str]:
    """Lemma → first CEFR level whose textbook frequency reaches ``min_freq``."""
    levels: dict[str, str] = {}
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            word = row["word"].strip().lower()
            freqs = [float(row[c] or 0) for c in FLELEX_COLUMNS]
            first = next((i for i, f in enumerate(freqs) if f >= min_freq), None)
            if first is not None and (word not in levels
                                      or first < LEVELS.index(levels[word])):
                levels[word] = LEVELS[first]
    return levels


def _easier(a: str, b: str) -> str:
    return a if LEVELS.index(a) <= LEVELS.index(b) else b


def build_lexicon(lexique: Path, flelex_crf: Path, out: Path,
                  min_freq: float = FLELEX_MIN_FREQ) -> int:
    """Write ``form\\tlemma\\tlevel\\tfreq`` rows to ``out``; return the number of rows."""
    flelex = _flelex_levels(flelex_crf, min_freq)
    rows: dict[str, tuple[str, str, float]] = {}
    for form, lemma, freq in _lexique_rows(lexique):
        by_freq = level_from_frequency(freq)
        level = _easier(flelex[lemma], by_freq) if lemma in flelex else by_freq
        rows[form] = (lemma, level, freq)
    for lemma, level in flelex.items():
        rows.setdefault(lemma, (lemma, level, 0.0))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("form\tlemma\tlevel\tfreq\n")
        for form in sorted(rows):
            lemma, level, freq = rows[form]
            fh.write(f"{form}\t{lemma}\t{level}\t{freq:g}\n")
    return len(rows)


@dataclass
class Lexicon:
    levels: dict[str, str]

    @classmethod
    def load(cls, path: Path) -> "Lexicon":
        with path.open(encoding="utf-8") as fh:
            return cls({row["form"]: row["level"]
                        for row in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)})

    def level_of(self, token: str) -> str | None:
        return self.levels.get(token.lower())

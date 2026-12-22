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

from tcf.text import normalize_word, strip_article, strip_elision

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
# Frequency per million (Lexique, lemma) → level, for lemmas FLELex does not list.
FREQ_LEVELS = ((100.0, "A1"), (30.0, "A2"), (10.0, "B1"), (3.0, "B2"), (1.0, "C1"))
FLELEX_MIN_FREQ = 50.0  # per million; chosen by `tcf tag calibrate` on 130 labelled items
FLELEX_COLUMNS = tuple(f"freq_{lvl.lower()}" for lvl in LEVELS)
_ELISION_IPA = {
    "d": "d",
    "j": "ʒ",
    "l": "l",
    "m": "m",
    "n": "n",
    "s": "s",
    "t": "t",
    "c": "s",
    "qu": "k",
    "jusqu": "ʒysk",
    "lorsqu": "lɔʁsk",
    "puisqu": "pɥisk",
}


def level_from_frequency(freq: float) -> str:
    for threshold, level in FREQ_LEVELS:
        if freq >= threshold:
            return level
    return "C2"


def _clean(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).replace("\t", " ").splitlines()).strip()


def _lexique_rows(path: Path) -> list[tuple[str, str, float, str, str, str, str]]:
    """(form, lemma, lemma_freq, ipa, pos, gender, verb_info) from Lexique's xlsx."""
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
    ipa_i = header.index("3_Phono_IPA") if "3_Phono_IPA" in header else None
    pos_i = header.index("5_Cgram") if "5_Cgram" in header else None
    gender_i = header.index("7_Genre") if "7_Genre" in header else None
    verb_i = header.index("9_InfoVER") if "9_InfoVER" in header else None
    best: dict[str, tuple[float, str, float, str, str, str, str]] = {}
    for row in rows:
        form_raw, lemma_raw = row[form_i], row[lemma_i]
        if not form_raw or not lemma_raw:
            continue
        form, lemma = _clean(form_raw).lower(), _clean(lemma_raw).lower()
        if not form or not lemma:
            continue
        word_freq = float(str(row[word_freq_i] or 0))
        lemma_freq = float(str(row[lemma_freq_i] or 0))
        if form not in best or word_freq > best[form][0]:
            ipa = _clean(row[ipa_i]) if ipa_i is not None else ""
            pos = _clean(row[pos_i]) if pos_i is not None else ""
            gender_raw = _clean(row[gender_i]).lower() if gender_i is not None else ""
            gender = gender_raw if gender_raw in ("m", "f") else ""
            verb_info = _clean(row[verb_i]) if verb_i is not None else ""
            best[form] = (word_freq, lemma, lemma_freq, ipa, pos, gender, verb_info)
    workbook.close()
    return [
        (form, lemma, lemma_freq, ipa, pos, gender, verb_info)
        for form, (_, lemma, lemma_freq, ipa, pos, gender, verb_info) in best.items()
    ]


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
    """Write ``form\\tlemma\\tlevel\\tfreq\\tipa\\tpos\\tgender\\tverb_info`` rows to ``out``."""
    flelex = _flelex_levels(flelex_crf, min_freq)
    rows: dict[str, tuple[str, str, float, str, str, str, str]] = {}
    for form, lemma, freq, ipa, pos, gender, verb_info in _lexique_rows(lexique):
        by_freq = level_from_frequency(freq)
        level = _easier(flelex[lemma], by_freq) if lemma in flelex else by_freq
        rows[form] = (lemma, level, freq, ipa, pos, gender, verb_info)
    for lemma, level in flelex.items():
        rows.setdefault(lemma, (lemma, level, 0.0, "", "", "", ""))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("form\tlemma\tlevel\tfreq\tipa\tpos\tgender\tverb_info\n")
        for form in sorted(rows):
            lemma, level, freq, ipa, pos, gender, verb_info = rows[form]
            fh.write(f"{form}\t{lemma}\t{level}\t{freq:g}\t{ipa}\t{pos}\t{gender}\t{verb_info}\n")
    return len(rows)


@dataclass(frozen=True, slots=True)
class WordInfo:
    form: str
    lemma: str
    level: str
    ipa: str | None = None
    pos: str | None = None
    gender: str | None = None
    verb_info: str | None = None


@dataclass
class Lexicon:
    entries: dict[str, WordInfo]

    @classmethod
    def load(cls, path: Path) -> "Lexicon":
        entries: dict[str, WordInfo] = {}
        with path.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
                form = row["form"]
                entries[form] = WordInfo(
                    form=form,
                    lemma=row.get("lemma") or form,
                    level=row["level"],
                    ipa=row.get("ipa") or None,
                    pos=row.get("pos") or None,
                    gender=row.get("gender") or None,
                    verb_info=row.get("verb_info") or None,
                )
        return cls(entries)

    def level_of(self, token: str) -> str | None:
        info = self.entries.get(token.lower())
        return info.level if info else None

    def lemma_of(self, token: str) -> str | None:
        info = self.entries.get(normalize_word(token))
        return info.lemma if info else None

    def info_of(self, word: str) -> WordInfo | None:
        norm = normalize_word(word)
        if not norm:
            return None
        if norm in self.entries:
            return self.entries[norm]
        stripped = strip_article(norm)
        if stripped and stripped in self.entries:
            return self.entries[stripped]
        elided = strip_elision(norm)
        if elided and elided in self.entries:
            return self.entries[elided]
        return None

    def _token_ipa(self, tok: str) -> str | None:
        info = self.entries.get(tok)
        if info and info.ipa:
            return info.ipa
        if "'" in tok:
            head, tail = tok.split("'", 1)
            if head in _ELISION_IPA and tail:
                tail_ipa = self._token_ipa(tail)
                if tail_ipa:
                    return _ELISION_IPA[head] + tail_ipa
        if "-" in tok:
            parts = [p for p in tok.split("-") if p]
            if parts:
                part_ipas = [
                    self.entries[p].ipa if p in self.entries else None for p in parts
                ]
                if all(part_ipas):
                    return " ".join(p for p in part_ipas if p)
        return None

    def ipa_of(self, phrase: str) -> str | None:
        core = strip_article(normalize_word(phrase))
        if not core:
            return None
        direct = self._token_ipa(core)
        if direct:
            return direct
        if " " in core:
            tokens = core.split()
            if len(tokens) <= 5:
                part_ipas = [self._token_ipa(t) for t in tokens]
                if all(part_ipas):
                    return " ".join(p for p in part_ipas if p)
        return None


_LEXICON_CACHE: dict[Path, tuple[int, int, Lexicon]] = {}


def load_optional_lexicon(path: Path) -> Lexicon | None:
    """Load ``path`` into memory, refreshing automatically when the file changes."""
    resolved = path.resolve()
    try:
        st = resolved.stat()
    except OSError:
        _LEXICON_CACHE.pop(resolved, None)
        return None
    cached = _LEXICON_CACHE.get(resolved)
    if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    lex = Lexicon.load(resolved)
    _LEXICON_CACHE[resolved] = (st.st_mtime_ns, st.st_size, lex)
    return lex

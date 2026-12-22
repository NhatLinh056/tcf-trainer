"""Turn downloaded sources into candidates that Claude can write exercises from.

* Tatoeba: short everyday sentences that have a reusable recording by a real
  person (dictation, sentence listening, vocabulary examples).
* Service-Public: 150–300-word excerpts of the official "vos droits" pages
  (reading texts about housing, work, papers, health…).

Candidates are filtered by estimated CEFR level and theme; nothing here writes
questions.
"""

import bz2
import csv
import io
import re
import tarfile
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import IO, get_args

from tcf.content.schemas import PUBLIC_LICENCES, Licence
from tcf.sources.lexicon import Lexicon
from tcf.sources.tagger import _words, text_level
from tcf.sources.themes import SERVICE_PUBLIC_SUBJECTS, theme_of

EXCLUDED_TAGS = frozenset({"quote", "translated quote", "familier", "vulgaire", "argot",
                           "sexual", "@check translation", "@please adopt", "@change",
                           "@needs native check"})
MIN_WORDS, MAX_WORDS = 5, 15
EXCERPT_MIN, EXCERPT_MAX = 150, 300
csv.field_size_limit(1 << 30)


def normalize_licence(raw: str) -> str | None:
    """Tatoeba's "CC BY-NC 4.0" → "CC-BY-NC-4.0"; empty → None (not reusable)."""
    raw = raw.strip()
    if not raw:
        return None
    value = raw.replace(" ", "-")
    return value if value in get_args(Licence) else "unknown"


def _rows(fh: IO[bytes]) -> Iterator[list[str]]:
    return csv.reader(io.TextIOWrapper(fh, encoding="utf-8"), delimiter="\t",
                      quoting=csv.QUOTE_NONE)


def _tar_rows(path: Path) -> Iterator[list[str]]:
    with tarfile.open(path) as tf:
        for member in tf.getmembers():
            fh = tf.extractfile(member) if member.isfile() else None
            if fh is not None:
                yield from _rows(fh)


@dataclass
class Candidate:
    id: int
    text: str
    words: int
    level: str
    theme: str | None
    audio_id: int
    audio_licence: str
    audio_author: str
    en: str | None
    vi: str | None = None


def tatoeba_candidates(
    folder: Path,
    lex: Lexicon,
    level: str,
    theme: str | None,
    limit: int,
    *,
    public_only: bool = False,
    has_vi: bool = False,
) -> list[Candidate]:
    vie_links_path = folder / "fra-vie_links.tsv.bz2"
    vie_path = folder / "vie_sentences.tsv.bz2"
    has_vie_dump = vie_links_path.is_file() and vie_path.is_file()
    if has_vi and not has_vie_dump:
        return []

    vie_links_all: dict[int, int] = {}
    if has_vi:
        with bz2.open(vie_links_path) as fh:
            for row in _rows(fh):
                if len(row) >= 2:
                    vie_links_all.setdefault(int(row[0]), int(row[1]))

    audio: dict[int, tuple[int, str, str]] = {}
    for row in _tar_rows(folder / "sentences_with_audio.tar.bz2"):
        licence = normalize_licence(row[3] if len(row) > 3 else "")
        if licence is None:
            continue
        if public_only and licence not in PUBLIC_LICENCES:
            continue
        audio[int(row[0])] = (int(row[1]), licence, row[2])
    excluded = {int(row[0]) for row in _tar_rows(folder / "tags.tar.bz2")
                if row[1] in EXCLUDED_TAGS or row[1].startswith("by ")}

    found: list[Candidate] = []
    with bz2.open(folder / "fra_sentences_detailed.tsv.bz2") as fh:
        for row in _rows(fh):
            sid, text = int(row[0]), row[2]
            if sid not in audio or sid in excluded:
                continue
            if has_vi and sid not in vie_links_all:
                continue
            words = _words(text)
            if not MIN_WORDS <= len(words) <= MAX_WORDS:
                continue
            sentence_theme = theme_of(words)
            if theme is not None and sentence_theme != theme:
                continue
            estimated = text_level(text, lex).level
            if estimated != level:
                continue
            audio_id, licence, author = audio[sid]
            found.append(Candidate(sid, text, len(words), estimated, sentence_theme, audio_id,
                                   licence, author, None))
    found.sort(key=lambda c: c.id)
    found = found[:limit]

    wanted = {c.id for c in found}
    links: dict[int, int] = {}
    with bz2.open(folder / "fra-eng_links.tsv.bz2") as fh:
        for row in _rows(fh):
            if int(row[0]) in wanted:
                links.setdefault(int(row[0]), int(row[1]))
    english: dict[int, str] = {}
    targets = set(links.values())
    with bz2.open(folder / "eng_sentences.tsv.bz2") as fh:
        for row in _rows(fh):
            if int(row[0]) in targets:
                english[int(row[0])] = row[2]
    for c in found:
        c.en = english.get(links.get(c.id, -1))

    if has_vie_dump and wanted:
        if has_vi:
            vie_links = {sid: vie_links_all[sid] for sid in wanted if sid in vie_links_all}
        else:
            vie_links = {}
            with bz2.open(vie_links_path) as fh:
                for row in _rows(fh):
                    if len(row) >= 2 and int(row[0]) in wanted:
                        vie_links.setdefault(int(row[0]), int(row[1]))
        if vie_links:
            vie_targets = set(vie_links.values())
            vietnamese: dict[int, str] = {}
            with bz2.open(vie_path) as fh:
                for row in _rows(fh):
                    if len(row) >= 3 and int(row[0]) in vie_targets:
                        vietnamese[int(row[0])] = row[2]
            for c in found:
                c.vi = vietnamese.get(vie_links.get(c.id, -1))
    return found


@dataclass
class Excerpt:
    fiche_id: str
    url: str
    title: str
    section: str
    subject: str
    theme: str | None
    text: str
    words: int
    level: str


_DC = "{http://purl.org/dc/elements/1.1/}"
_SKIP = {"Titre", "TitreRiche", "TitreFlottant", "Condition", "Tableau", "Source", "Reference",
         "OuSAdresser", "ServiceEnLigne", "PourEnSavoirPlus", "QuiPeutMAider", "LienExterne",
         "RessourceWeb"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _paragraphs(el: ET.Element) -> Iterator[tuple[str, str]]:
    """(chapter title, paragraph text) in document order, skipping tables and link blocks."""
    def walk(node: ET.Element, chapter: str) -> Iterator[tuple[str, str]]:
        for child in node:
            name = _local(child.tag)
            if name in _SKIP:
                continue
            if name in ("Chapitre", "SousChapitre"):
                title = child.find("Titre")
                heading = " ".join("".join(title.itertext()).split()) if title is not None else ""
                yield from walk(child, heading or chapter)
            elif name == "Paragraphe":
                text = " ".join("".join(child.itertext()).split())
                if text:
                    yield chapter, text
            elif name == "Item":
                text = " ".join("".join(child.itertext()).split())
                if text:
                    yield chapter, f"- {text}"
            else:
                yield from walk(child, chapter)
    yield from walk(el, "")


def service_public_excerpts(archive: Path, lex: Lexicon, level: str, theme: str | None,
                            limit: int) -> list[Excerpt]:
    found: list[Excerpt] = []
    with zipfile.ZipFile(archive) as z:
        for name in sorted(n for n in z.namelist() if re.fullmatch(r"(?:.*/)?F\d+\.xml", n)):
            root = ET.fromstring(z.read(name))
            subject_el = root.find(f"{_DC}subject")
            subject = (subject_el.text or "") if subject_el is not None else ""
            fiche_theme = SERVICE_PUBLIC_SUBJECTS.get(subject.split(",")[0].strip())
            if theme is not None and fiche_theme != theme:
                continue
            title_el = root.find(f"{_DC}title")
            title = (title_el.text or "").strip() if title_el is not None else ""
            fid = root.get("ID") or Path(name).stem
            url = root.get("spUrl") or ""

            buffer: list[str] = []
            section = ""
            chunks: list[tuple[str, str]] = []
            seen: set[str] = set()
            for chapter, para in _paragraphs(root):
                if para in seen:  # conditional blocks repeat the same paragraph
                    continue
                seen.add(para)
                n = len(para.split())
                if n > EXCERPT_MAX:
                    buffer = []
                    continue
                if buffer and sum(len(p.split()) for p in buffer) + n > EXCERPT_MAX:
                    buffer = []
                if not buffer:
                    section = chapter
                buffer.append(para)
                if sum(len(p.split()) for p in buffer) >= EXCERPT_MIN:
                    chunks.append((section, "\n".join(buffer)))
                    buffer = []
            for section_title, text in chunks:
                estimated = text_level(text, lex).level
                if estimated == level:
                    found.append(Excerpt(fid, url, title, section_title, subject, fiche_theme,
                                         text, len(text.split()), estimated))
            if len(found) >= limit:
                break
    return found[:limit]

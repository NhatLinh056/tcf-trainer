"""Local loader for Mozilla Common Voice French dumps (CC0-1.0, multi-accent)."""

import csv
import io
import re
import tarfile
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from tcf.audio.builder import human_key
from tcf.content.schemas import DictationItem
from tcf.sources.lexicon import Lexicon
from tcf.sources.tagger import _words, text_level
from tcf.sources.themes import theme_of
from tcf.text import normalize_word

MIN_WORDS, MAX_WORDS = 5, 15
CV_SOURCE_URL = "https://commonvoice.mozilla.org/"
_SENTENCE_END = re.compile(r"[.?!]$")
_BAD_TEXT = re.compile(r"\d|https?://|www\.|[\[\]]", re.IGNORECASE)


@dataclass
class CommonVoiceCandidate:
    clip_path: str
    sentence: str
    words: int
    level: str
    theme: str | None
    accent: str
    client_id: str
    up_votes: int


def _find_validated_tsv(directory: Path) -> Path:
    direct = directory / "validated.tsv"
    if direct.is_file():
        return direct
    matches = sorted(directory.rglob("validated.tsv"))
    if not matches:
        raise FileNotFoundError(f"No validated.tsv found in {directory}")
    return matches[0]


def _iter_validated_rows(source_path: Path) -> Iterator[dict[str, str]]:
    if source_path.is_dir():
        tsv = _find_validated_tsv(source_path)
        with tsv.open(encoding="utf-8") as fh:
            yield from csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
        return
    with tarfile.open(source_path) as tf:
        member = next(
            (m for m in tf.getmembers() if m.isfile() and Path(m.name).name == "validated.tsv"),
            None,
        )
        if member is None:
            raise FileNotFoundError(f"No validated.tsv found in {source_path}")
        raw_fh = tf.extractfile(member)
        if raw_fh is None:
            return
        with io.TextIOWrapper(raw_fh, encoding="utf-8") as text_fh:
            yield from csv.DictReader(text_fh, delimiter="\t", quoting=csv.QUOTE_NONE)


def _read_clips(source_path: Path, clip_names: set[str]) -> dict[str, bytes]:
    if not clip_names:
        return {}
    found: dict[str, bytes] = {}
    if source_path.is_dir():
        base = _find_validated_tsv(source_path).parent / "clips"
        for name in clip_names:
            clip = base / name
            if clip.is_file():
                found[name] = clip.read_bytes()
        return found
    with tarfile.open(source_path) as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            name = Path(member.name).name
            if name in clip_names:
                fh = tf.extractfile(member)
                if fh is not None:
                    found[name] = fh.read()
                if len(found) == len(clip_names):
                    break
    return found


def _clean_sentence(text: str) -> bool:
    stripped = text.strip()
    return bool(
        stripped
        and _SENTENCE_END.search(stripped)
        and not _BAD_TEXT.search(stripped)
    )


def common_voice_candidates(
    source_path: Path,
    lex: Lexicon,
    level: str,
    theme: str | None,
    limit: int,
    *,
    accent: str | None = None,
    min_up_votes: int = 2,
    max_per_speaker: int = 2,
) -> list[CommonVoiceCandidate]:
    """Filter validated Common Voice rows by votes, accent, speaker cap, theme, and level."""
    accent_filter = accent.strip().lower() if accent else None
    seen_sentences: set[str] = set()
    speaker_counts: Counter[str] = Counter()
    found: list[CommonVoiceCandidate] = []

    for row in _iter_validated_rows(source_path):
        clip = (row.get("path") or "").strip()
        sentence = " ".join((row.get("sentence") or "").split())
        if not clip or not _clean_sentence(sentence):
            continue
        try:
            up_votes = int(row.get("up_votes") or 0)
            down_votes = int(row.get("down_votes") or 0)
        except ValueError:
            continue
        if up_votes < min_up_votes or down_votes != 0:
            continue
        row_accent = (row.get("accents") or row.get("accent") or "").strip()
        if accent_filter and accent_filter not in row_accent.lower():
            continue
        client_id = (row.get("client_id") or "").strip()
        if client_id and speaker_counts[client_id] >= max_per_speaker:
            continue
        norm = normalize_word(sentence)
        if norm in seen_sentences:
            continue
        words = _words(sentence)
        if not MIN_WORDS <= len(words) <= MAX_WORDS:
            continue
        row_theme = theme_of(words)
        if theme is not None and row_theme != theme:
            continue
        estimated = text_level(sentence, lex).level
        if estimated != level:
            continue
        seen_sentences.add(norm)
        if client_id:
            speaker_counts[client_id] += 1
        found.append(CommonVoiceCandidate(
            clip_path=clip,
            sentence=sentence,
            words=len(words),
            level=estimated,
            theme=row_theme,
            accent=row_accent,
            client_id=client_id,
            up_votes=up_votes,
        ))
        if len(found) >= limit:
            break
    return found


def build_common_voice_pack(
    source_path: Path,
    lex: Lexicon,
    audio_dir: Path,
    out_yaml: Path,
    *,
    level: str,
    theme: str | None = None,
    accent: str | None = None,
    dictations: int = 5,
    sentences_per_dictation: int = 5,
    day: date | None = None,
) -> int:
    """Copy local Common Voice MP3 clips into ``audio_dir`` and write a dictation YAML pack."""
    if not 4 <= sentences_per_dictation <= 8:
        raise ValueError("sentences_per_dictation must be between 4 and 8")
    candidates = common_voice_candidates(
        source_path,
        lex,
        level,
        theme,
        limit=dictations * sentences_per_dictation,
        accent=accent,
    )
    chunks = [
        candidates[i : i + sentences_per_dictation]
        for i in range(0, len(candidates), sentences_per_dictation)
    ]
    chunks = [c for c in chunks if len(c) >= 4][:dictations]
    if not chunks:
        return 0

    clip_names = {Path(c.clip_path).name for chunk in chunks for c in chunk}
    clips = _read_clips(source_path, clip_names)
    audio_dir.mkdir(parents=True, exist_ok=True)
    retrieved = (day or date.today()).isoformat()
    items: list[dict[str, object]] = []

    for idx, chunk in enumerate(chunks, start=1):
        if any(Path(c.clip_path).name not in clips for c in chunk):
            continue
        audio_refs: list[dict[str, str]] = []
        for c in chunk:
            clip_name = Path(c.clip_path).name
            ref_url = f"common-voice://{clip_name}"
            dest = audio_dir / f"{human_key(ref_url)}.mp3"
            if not dest.is_file():
                tmp = dest.with_suffix(".tmp")
                tmp.write_bytes(clips[clip_name])
                tmp.replace(dest)
            audio_refs.append({
                "url": ref_url,
                "licence": "CC0-1.0",
                "author": f"Common Voice ({c.accent})" if c.accent else "Common Voice",
            })
        topic_counts = Counter(c.theme for c in chunk if c.theme)
        topic = theme or (topic_counts.most_common(1)[0][0] if topic_counts else "quotidien")
        title = (
            f"Dictée Common Voice {level} ({accent}) #{idx}"
            if accent
            else f"Dictée Common Voice {level} #{idx}"
        )
        raw_item: dict[str, object] = {
            "id": f"di-{level.lower()}-cv-{idx:04d}",
            "level": level,
            "topic": topic,
            "title": title,
            "voice": "f1",
            "source": {
                "name": "Mozilla Common Voice",
                "url": CV_SOURCE_URL,
                "licence": "CC0-1.0",
                "author": "Common Voice contributors",
                "retrieved": retrieved,
            },
            "level_source": "auto",
            "sentences": [c.sentence for c in chunk],
            "audio": audio_refs,
        }
        DictationItem.model_validate(raw_item)
        items.append(raw_item)

    if not items:
        return 0
    out_yaml.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump({"kind": "dictation", "items": items}, allow_unicode=True,
                          sort_keys=False, width=100)
    out_yaml.write_text(text, encoding="utf-8", newline="\n")
    return len(items)

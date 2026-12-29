"""Generate the audio files for content, cached by a hash of voice and text.

Dictations that come with recordings by real people (``audio_refs``, e.g. from
Tatoeba) are downloaded once instead, at most one file per ``delay`` seconds.
Words with a recording (``audio_ref``, from Lingua Libre) get it downloaded as
well as their generated audio, so the learner can play either.
"""

import hashlib
import io
import time
import urllib.error
import urllib.request
import wave
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.synth import Synthesizer
from tcf.audio.urls import audio_url_for
from tcf.audio.voices import VOICE_MAP
from tcf.config import get_settings
from tcf.content.models import Dictation, GrammarNote, Question, VocabEntry

VOCAB_VOICE = "f1"


@dataclass
class BuildReport:
    generated: int = 0
    skipped: int = 0
    downloaded: int = 0
    failed: list[str] = field(default_factory=list)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def audio_key(voice: str, text: str) -> str:
    return _hash(f"{VOICE_MAP[voice].key()}|{text}")


def script_key(turns: Iterable[dict[str, Any]]) -> str:
    return _hash("\n".join(f"{VOICE_MAP[t['voice']].key()}|{t['text']}" for t in turns))


def human_key(url: str) -> str:
    return "h-" + _hash(url)


def piper_voice_ready(voices_dir: Path, voice: str = VOCAB_VOICE) -> bool:
    """True when the Piper ONNX model for ``voice`` is present locally."""
    return (voices_dir / f"{VOICE_MAP[voice].model}.onnx").is_file()


def ensure_vocab_audio(entry: VocabEntry, synth: Synthesizer, audio_dir: Path) -> str:
    """Synthesize and attach WAV audio for one vocab entry if missing; return its key."""
    audio_dir.mkdir(parents=True, exist_ok=True)
    key = audio_key(VOCAB_VOICE, entry.fr)
    path = audio_dir / f"{key}.wav"
    if not path.is_file():
        _write(path, synth.synthesize(entry.fr, VOCAB_VOICE))
    entry.audio_key = key
    return key


def user_agent(contact: str | None) -> str:
    """A descriptive User-Agent; Wikimedia throttles clients without one much harder.

    Its policy also asks for a way to reach the operator: ``TCF_DOWNLOAD_CONTACT``
    (never committed) adds one.
    """
    about = "personal French study app run locally; low volume"
    return f"TCFTrainer/0.1 ({about}{'; ' + contact if contact else ''}) python-urllib/3"


class RateLimited(OSError):
    """HTTP 429: the server asks us to wait ``retry_after`` seconds."""

    def __init__(self, retry_after: float) -> None:
        super().__init__(f"rate limited, retry after {retry_after}s")
        self.retry_after = retry_after


def http_bytes(url: str) -> bytes:
    contact = get_settings().download_contact
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(contact)})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (content URLs)
            data: bytes = response.read()
    except urllib.error.HTTPError as error:
        if error.code == 429:
            header = error.headers.get("Retry-After", "")
            raise RateLimited(float(header) if header.isdigit() else 10.0) from error
        raise
    return data


DOWNLOAD_ATTEMPTS = 3
RATE_LIMIT_ATTEMPTS = 20
MAX_RETRY_AFTER = 120.0


def _fetch_with_retries(fetch: Callable[[str], bytes], url: str, delay: float) -> bytes | None:
    """The recording, or None after DOWNLOAD_ATTEMPTS network failures.

    A 429 does not count as a failure: wait as long as the server asks (up to
    RATE_LIMIT_ATTEMPTS times), since the file is fine and only the pace is not.
    """
    failures = limited = 0
    while True:
        try:
            return fetch(url)
        except RateLimited as error:
            limited += 1
            if limited > RATE_LIMIT_ATTEMPTS:
                return None
            time.sleep(min(error.retry_after, MAX_RETRY_AFTER))
        except OSError:
            failures += 1
            if failures >= DOWNLOAD_ATTEMPTS:
                return None
            if delay:
                time.sleep(delay * 5 * failures)


def concat_wav(chunks: list[bytes], pause_ms: int = 400) -> bytes:
    """Join WAV chunks with silence between them; all chunks must share one format."""
    params = None
    frames: list[bytes] = []
    for chunk in chunks:
        with wave.open(io.BytesIO(chunk), "rb") as w:
            current = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if params is None:
                params = current
            elif current != params:
                raise ValueError(f"cannot join WAV formats {params} and {current}")
            frames.append(w.readframes(w.getnframes()))
    if params is None:
        raise ValueError("nothing to join")
    channels, width, rate = params
    silence = b"\x00" * (int(rate * pause_ms / 1000) * channels * width)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(silence.join(frames))
    return out.getvalue()


def _write(path: Path, data: bytes) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def _synthesize_all(
    synth: Synthesizer, clips: set[tuple[str, str]]
) -> dict[tuple[str, str], bytes]:
    """Synthesize (voice, text) clips, one batch per voice when the backend supports it."""
    out: dict[tuple[str, str], bytes] = {}
    by_voice: dict[str, list[str]] = {}
    for voice, text in sorted(clips):
        by_voice.setdefault(voice, []).append(text)
    many = getattr(synth, "synthesize_many", None)
    for voice, texts in by_voice.items():
        audio = many(texts, voice) if many else [synth.synthesize(t, voice) for t in texts]
        out.update({(voice, t): a for t, a in zip(texts, audio, strict=True)})
    return out


def build_audio(
    session: Session, synth: Synthesizer, audio_dir: Path,
    fetch_audio: Callable[[str], bytes] = http_bytes, delay: float = 1.0,
) -> BuildReport:
    """Create missing audio for listening, dictation, vocabulary and grammar examples.

    Pass 1 works out every file that is needed and which (voice, text) clips are
    missing; pass 2 synthesizes those clips in batches and writes the files.
    """
    audio_dir.mkdir(parents=True, exist_ok=True)
    report = BuildReport()
    needed: dict[str, list[tuple[str, str]]] = {}  # file key -> clips joined into that file

    def plan(key: str, clips: list[tuple[str, str]]) -> str:
        if audio_url_for(key, audio_dir):  # .wav, or .mp3 from an unpacked media archive
            report.skipped += 1
        else:
            needed.setdefault(key, clips)
        return key

    for q in session.scalars(select(Question).where(Question.active.is_(True),
                                                    Question.section == "listening")):
        if q.script:
            q.audio_key = plan(script_key(q.script),
                               [(t["voice"], t["text"]) for t in q.script])
    downloads: dict[str, str] = {}  # key -> url

    def download(url: str) -> str:
        key = human_key(url)
        if (audio_dir / f"{key}.mp3").is_file():
            report.skipped += 1
        elif url.startswith(("common-voice://", "local://")):
            report.failed.append(url)
        else:
            downloads[key] = url
        return key

    for d in session.scalars(select(Dictation).where(Dictation.active.is_(True))):
        if d.audio_refs:
            d.audio_keys = [download(ref["url"]) for ref in d.audio_refs]
        else:
            d.audio_keys = [plan(audio_key(d.voice, s), [(d.voice, s)]) for s in d.sentences]
    for note in session.scalars(select(GrammarNote).where(GrammarNote.active.is_(True))):
        if note.examples:
            note.examples = [
                {**ex, "audio_key": plan(audio_key(VOCAB_VOICE, ex["fr"]),
                                         [(VOCAB_VOICE, ex["fr"])])}
                for ex in note.examples
            ]
    for e in session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True))):
        e.audio_key = plan(audio_key(VOCAB_VOICE, e.fr), [(VOCAB_VOICE, e.fr)])
        if e.audio_ref:
            download(e.audio_ref["url"])

    audio = _synthesize_all(synth, {clip for clips in needed.values() for clip in clips})
    for key, clips in needed.items():
        parts = [audio[clip] for clip in clips]
        _write(audio_dir / f"{key}.wav", parts[0] if len(parts) == 1 else concat_wav(parts))
        report.generated += 1
    for n, (key, url) in enumerate(downloads.items()):
        if n and delay:
            time.sleep(delay)
        data = _fetch_with_retries(fetch_audio, url, delay)
        if data is None:
            report.failed.append(url)  # tried again on the next build
            continue
        _write(audio_dir / f"{key}.mp3", data)
        report.downloaded += 1

    session.flush()
    return report


def link_existing_audio(session: Session, audio_dir: Path) -> int:
    """Populate ``audio_key``/``audio_keys`` columns for audio files already in ``audio_dir``.

    Uses the exact deterministic keys produced by ``build_audio`` so cloud deployments
    can attach pre-packed ``.mp3``/``.wav`` media without Piper TTS or downloads.
    """
    if not audio_dir.is_dir():
        return 0
    updated = 0

    def has_file(key: str) -> bool:
        return audio_url_for(key, audio_dir) is not None

    for q in session.scalars(
        select(Question).where(Question.active.is_(True), Question.section == "listening")
    ):
        if q.script:
            k = script_key(q.script)
            if has_file(k) and q.audio_key != k:
                q.audio_key = k
                updated += 1

    for d in session.scalars(select(Dictation).where(Dictation.active.is_(True))):
        if d.audio_refs:
            keys: list[str | None] = [
                human_key(ref["url"]) if has_file(human_key(ref["url"])) else None
                for ref in d.audio_refs
            ]
        else:
            keys = [
                audio_key(d.voice, s) if has_file(audio_key(d.voice, s)) else None
                for s in d.sentences
            ]
        if d.audio_keys != keys:
            d.audio_keys = keys
            updated += 1

    for note in session.scalars(select(GrammarNote).where(GrammarNote.active.is_(True))):
        if note.examples:
            new_examples = [
                (
                    {**ex, "audio_key": audio_key(VOCAB_VOICE, ex["fr"])}
                    if has_file(audio_key(VOCAB_VOICE, ex["fr"]))
                    else ex
                )
                for ex in note.examples
            ]
            if note.examples != new_examples:
                note.examples = new_examples
                updated += 1

    for e in session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True))):
        k = audio_key(VOCAB_VOICE, e.fr)
        if has_file(k) and e.audio_key != k:
            e.audio_key = k
            updated += 1

    session.flush()
    return updated

"""Generate the audio files for content, cached by a hash of voice and text."""

import hashlib
import io
import wave
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from tcf.audio.synth import Synthesizer
from tcf.audio.voices import VOICE_MAP
from tcf.content.models import Dictation, Question, VocabEntry

VOCAB_VOICE = "f1"


@dataclass
class BuildReport:
    generated: int = 0
    skipped: int = 0


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def audio_key(voice: str, text: str) -> str:
    return _hash(f"{VOICE_MAP[voice].key()}|{text}")


def script_key(turns: Iterable[dict[str, Any]]) -> str:
    return _hash("\n".join(f"{VOICE_MAP[t['voice']].key()}|{t['text']}" for t in turns))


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


def build_audio(session: Session, synth: Synthesizer, audio_dir: Path) -> BuildReport:
    """Create missing audio for listening questions, dictation sentences and vocabulary.

    Pass 1 works out every file that is needed and which (voice, text) clips are
    missing; pass 2 synthesizes those clips in batches and writes the files.
    """
    audio_dir.mkdir(parents=True, exist_ok=True)
    report = BuildReport()
    needed: dict[str, list[tuple[str, str]]] = {}  # file key -> clips joined into that file

    def plan(key: str, clips: list[tuple[str, str]]) -> str:
        if (audio_dir / f"{key}.wav").is_file():
            report.skipped += 1
        else:
            needed.setdefault(key, clips)
        return key

    for q in session.scalars(select(Question).where(Question.active.is_(True),
                                                    Question.section == "listening")):
        if q.script:
            q.audio_key = plan(script_key(q.script),
                               [(t["voice"], t["text"]) for t in q.script])
    for d in session.scalars(select(Dictation).where(Dictation.active.is_(True))):
        d.audio_keys = [plan(audio_key(d.voice, s), [(d.voice, s)]) for s in d.sentences]
    for e in session.scalars(select(VocabEntry).where(VocabEntry.active.is_(True),
                                                      VocabEntry.source == "content")):
        e.audio_key = plan(audio_key(VOCAB_VOICE, e.fr), [(VOCAB_VOICE, e.fr)])

    audio = _synthesize_all(synth, {clip for clips in needed.values() for clip in clips})
    for key, clips in needed.items():
        parts = [audio[clip] for clip in clips]
        _write(audio_dir / f"{key}.wav", parts[0] if len(parts) == 1 else concat_wav(parts))
        report.generated += 1

    session.flush()
    return report

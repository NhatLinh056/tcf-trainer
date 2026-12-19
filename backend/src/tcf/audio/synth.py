"""Text-to-speech backends. Piper (GPL) is run as a separate process, never imported."""

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Protocol

from tcf.audio.voices import VOICE_MAP


class Synthesizer(Protocol):
    def synthesize(self, text: str, voice: str) -> bytes:
        """Return WAV bytes of ``text`` spoken with content voice ``voice`` (f1, m1, ...)."""
        ...


class PiperSynthesizer:
    def __init__(self, voices_dir: Path) -> None:
        self.voices_dir = voices_dir

    def _command(self, voice: str) -> list[str]:
        spec = VOICE_MAP[voice]
        cmd = [sys.executable, "-m", "piper", "-m", spec.model, "--data-dir",
               str(self.voices_dir), "--length-scale", str(spec.length_scale)]
        if spec.speaker is not None:
            cmd += ["-s", str(spec.speaker)]
        return cmd

    def _run(self, cmd: list[str], stdin: bytes = b"") -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(cmd, input=stdin, capture_output=True, check=False,
                              env={**os.environ, "PYTHONUTF8": "1"})

    def synthesize_many(self, texts: list[str], voice: str) -> list[bytes]:
        """One Piper process for many lines; falls back to one call per text on mismatch."""
        lines = [" ".join(t.split()) for t in texts]
        with tempfile.TemporaryDirectory() as tmp:
            input_file = Path(tmp) / "input.txt"
            input_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            out_dir = Path(tmp) / "out"
            out_dir.mkdir()
            result = self._run(self._command(voice) + ["-i", str(input_file), "-d", str(out_dir)])
            written = re.findall(r"Wrote (.+?\.wav)", result.stderr.decode(errors="replace"))
            if result.returncode == 0 and len(written) == len(lines):
                return [Path(p.strip()).read_bytes() for p in written]
        return [self.synthesize(t, voice) for t in texts]

    def synthesize(self, text: str, voice: str) -> bytes:
        result = self._run(self._command(voice) + ["-f", "-"], text.encode("utf-8"))
        if result.returncode != 0 or not result.stdout.startswith(b"RIFF"):
            detail = result.stderr.decode(errors="replace")
            raise RuntimeError(f"piper failed for {voice!r}: {detail}")
        return result.stdout

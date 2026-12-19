"""Public URLs of generated audio files."""

from pathlib import Path


def audio_url_for(key: str | None, audio_dir: Path) -> str | None:
    """``/audio/<key>.wav`` when the file has been generated, else ``None``."""
    if key and (audio_dir / f"{key}.wav").is_file():
        return f"/audio/{key}.wav"
    return None

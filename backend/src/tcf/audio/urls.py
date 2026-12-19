"""Public URLs of generated audio files."""

from pathlib import Path

AUDIO_EXTENSIONS = (".wav", ".mp3")  # generated speech, recordings by real people


def audio_url_for(key: str | None, audio_dir: Path) -> str | None:
    """``/audio/<key>.wav`` or ``.mp3`` when the file exists, else ``None``."""
    if key:
        for ext in AUDIO_EXTENSIONS:
            if (audio_dir / f"{key}{ext}").is_file():
                return f"/audio/{key}{ext}"
    return None

"""Application settings, read from environment variables prefixed with ``TCF_``."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Normalize standard postgres:// / postgresql:// URLs (e.g. Neon, Render) for psycopg3."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TCF_")

    database_url: str = "postgresql+psycopg://tcf:tcf@localhost:5433/tcf"
    content_dir: Path = Path("../content")
    local_content_dir: Path = Path("../content-local")
    audio_dir: Path = Path("../data/audio")
    voices_dir: Path = Path("../data/voices")
    data_dir: Path = Path("../data")
    download_contact: str | None = None  # named in the User-Agent of recording downloads
    static_dir: Path | None = None
    app_password: str | None = None
    multi_user: bool = False
    max_spaces: int = 100
    media_url: str | None = None

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: object) -> object:
        if isinstance(value, str):
            return normalize_database_url(value)
        return value

    @property
    def sources_dir(self) -> Path:
        return self.data_dir / "sources"

    @property
    def lexicon_path(self) -> Path:
        return self.data_dir / "lexicon.tsv"


@lru_cache
def get_settings() -> Settings:
    return Settings()

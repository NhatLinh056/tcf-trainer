"""Application settings, read from environment variables prefixed with ``TCF_``."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TCF_")

    database_url: str = "postgresql+psycopg://tcf:tcf@localhost:5433/tcf"
    content_dir: Path = Path("../content")
    local_content_dir: Path = Path("../content-local")
    audio_dir: Path = Path("../data/audio")
    voices_dir: Path = Path("../data/voices")
    data_dir: Path = Path("../data")
    download_contact: str | None = None  # named in the User-Agent of recording downloads

    @property
    def sources_dir(self) -> Path:
        return self.data_dir / "sources"

    @property
    def lexicon_path(self) -> Path:
        return self.data_dir / "lexicon.tsv"


@lru_cache
def get_settings() -> Settings:
    return Settings()

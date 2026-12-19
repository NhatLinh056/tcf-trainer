"""The hand-written Alembic migrations must produce exactly the models' schema."""

from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import tcf.models  # noqa: F401
from alembic import command
from tcf.config import get_settings
from tcf.db import Base
from tests.conftest import TEST_DATABASE_URL

BACKEND = Path(__file__).parent.parent


def test_migrations_match_models(monkeypatch: pytest.MonkeyPatch) -> None:
    url = make_url(TEST_DATABASE_URL).set(database="tcf_migcheck")
    admin = create_engine(make_url(TEST_DATABASE_URL).set(database="postgres"),
                          isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS tcf_migcheck"))
        conn.execute(text("CREATE DATABASE tcf_migcheck"))
    admin.dispose()

    monkeypatch.setenv("TCF_DATABASE_URL", url.render_as_string(hide_password=False))
    get_settings.cache_clear()
    try:
        command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")
    finally:
        get_settings.cache_clear()

    engine = create_engine(url)
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diff == []

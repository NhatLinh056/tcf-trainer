"""Shared test fixtures.

Every test runs inside a transaction on the test database that is rolled back
afterwards, so tests never see each other's rows.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.orm import Session

from tcf.db import Base, get_session
from tcf.main import create_app

TEST_DATABASE_URL = os.environ.get(
    "TCF_TEST_DATABASE_URL", "postgresql+psycopg://tcf:tcf@localhost:5433/tcf_test"
)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    import tcf.models  # noqa: F401  (registers every model on Base.metadata)

    eng = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def connection(engine: Engine) -> Iterator[Connection]:
    conn = engine.connect()
    trans = conn.begin()
    yield conn
    trans.rollback()
    conn.close()


@pytest.fixture()
def session(connection: Connection) -> Iterator[Session]:
    sess = Session(bind=connection, join_transaction_mode="create_savepoint")
    yield sess
    sess.close()


@pytest.fixture()
def client(session: Session) -> Iterator[TestClient]:
    app = create_app()

    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_session] = override
    with TestClient(app) as c:
        yield c

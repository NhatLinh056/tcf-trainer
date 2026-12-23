"""Database engine, session factory and the declarative base for all models."""

from collections.abc import Iterator
from functools import lru_cache

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from tcf.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def engine_for(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def get_engine() -> Engine:
    return engine_for(get_settings().database_url)


def session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session(request: Request) -> Iterator[Session]:
    """FastAPI dependency: one session per request, scoped to learner schema if set."""
    space: str | None = getattr(request.state, "space_schema", None)
    if space:
        # Strict validation prevents any SQL injection via schema identifier.
        from tcf.spaces import is_valid_space

        if not is_valid_space(space):
            raise ValueError(f"Invalid learner space schema: {space!r}")
        engine = getattr(request.app.state, "engine", None) or get_engine()
        conn = engine.connect()
        try:
            conn.exec_driver_sql(f'SET search_path TO "{space}"')
            session = Session(bind=conn, expire_on_commit=False)
            try:
                yield session
            finally:
                session.close()
        finally:
            try:
                conn.exec_driver_sql("SET search_path TO public")
                conn.commit()
            except Exception:
                pass
            conn.close()
        return

    with session_factory()() as session:
        yield session

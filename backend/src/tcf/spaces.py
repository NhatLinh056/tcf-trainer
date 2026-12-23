"""Per-learner isolated PostgreSQL schemas ("spaces") for multi-user cloud deployments."""

import contextlib
import re
import secrets
import threading
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import Engine, text

from tcf.config import Settings, get_settings
from tcf.db import Base, engine_for

SPACE_COOKIE = "tcf_space"
SPACE_HEADER = "x-tcf-space"
SPACE_RE = re.compile(r"^u_[a-z0-9]{8,16}$")
CONTENT_TABLES = (
    "grammar_notes",
    "passages",
    "questions",
    "dictations",
    "units",
    "vocab_entries",
)

_LOCK = threading.Lock()
_READY_SCHEMAS: set[tuple[int, str]] = set()

router = APIRouter(tags=["spaces"])
SettingsDep = Annotated[Settings, Depends(get_settings)]


def is_valid_space(name: str | None) -> bool:
    return bool(name and SPACE_RE.fullmatch(name))


def generate_space_id() -> str:
    return f"u_{secrets.token_hex(5)}"


def clear_space_cache() -> None:
    """Clear in-memory schema readiness cache (useful for tests)."""
    with _LOCK:
        _READY_SCHEMAS.clear()


def schema_exists(engine: Engine, schema: str) -> bool:
    if not is_valid_space(schema):
        return False
    with engine.connect() as conn:
        found = conn.execute(
            text("SELECT 1 FROM information_schema.schemata WHERE schema_name = :s"),
            {"s": schema},
        ).scalar()
    return found is not None


def count_user_spaces(engine: Engine) -> int:
    with engine.connect() as conn:
        total = conn.execute(
            text("SELECT count(*) FROM information_schema.schemata WHERE schema_name LIKE 'u\\_%'")
        ).scalar()
    return int(total or 0)


def _copy_content_sql(schema: str, table: str) -> str:
    cols = ", ".join(f'"{col.name}"' for col in Base.metadata.tables[table].columns)
    where = " WHERE source = 'content'" if table == "vocab_entries" else ""
    return (
        f'INSERT INTO "{schema}"."{table}" ({cols}) '
        f'SELECT {cols} FROM public."{table}"{where} '
        "ON CONFLICT DO NOTHING"
    )


def sync_content_to_schema(engine: Engine, schema: str) -> None:
    """Copy canonical learning content from ``public`` into a learner schema."""
    if not is_valid_space(schema):
        raise ValueError(f"Invalid learner space schema: {schema!r}")
    import tcf.models  # noqa: F401  (ensure Base.metadata knows all table columns)

    with engine.begin() as conn:
        for table in CONTENT_TABLES:
            conn.exec_driver_sql(_copy_content_sql(schema, table))


def sync_audio_keys_to_all_spaces(engine: Engine) -> int:
    """Propagate updated ``audio_key``/``audio_keys``/``examples`` from ``public`` to spaces."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT schema_name FROM information_schema.schemata "
                "WHERE schema_name LIKE 'u\\_%'"
            )
        ).scalars().all()
    schemas = [s for s in rows if is_valid_space(s)]
    if not schemas:
        return 0
    with engine.begin() as conn:
        for schema in schemas:
            conn.exec_driver_sql(
                f'UPDATE "{schema}".questions dst '
                "SET audio_key = src.audio_key "
                "FROM public.questions src "
                "WHERE dst.id = src.id AND dst.audio_key IS DISTINCT FROM src.audio_key"
            )
            conn.exec_driver_sql(
                f'UPDATE "{schema}".dictations dst '
                "SET audio_keys = src.audio_keys "
                "FROM public.dictations src "
                "WHERE dst.id = src.id "
                "AND dst.audio_keys::text IS DISTINCT FROM src.audio_keys::text"
            )
            conn.exec_driver_sql(
                f'UPDATE "{schema}".grammar_notes dst '
                "SET examples = src.examples "
                "FROM public.grammar_notes src "
                "WHERE dst.id = src.id "
                "AND dst.examples::text IS DISTINCT FROM src.examples::text"
            )
            conn.exec_driver_sql(
                f'UPDATE "{schema}".vocab_entries dst '
                "SET audio_key = src.audio_key "
                "FROM public.vocab_entries src "
                "WHERE dst.id = src.id AND dst.source = 'content' "
                "AND dst.audio_key IS DISTINCT FROM src.audio_key"
            )
    return len(schemas)


def ensure_space(
    engine: Engine,
    schema: str,
    *,
    allow_create: bool,
    max_spaces: int = 100,
) -> None:
    """Ensure a learner schema exists, has all tables, and contains canonical content."""
    if not is_valid_space(schema):
        raise HTTPException(422, "Mã hồ sơ không hợp lệ.")
    cache_key = (id(engine), schema)
    with _LOCK:
        if cache_key in _READY_SCHEMAS:
            return
        exists = schema_exists(engine, schema)
        if not exists:
            if not allow_create:
                raise HTTPException(404, "Không tìm thấy mã hồ sơ này.")
            if count_user_spaces(engine) >= max_spaces:
                raise HTTPException(429, "Đã đạt giới hạn số hồ sơ trên máy chủ.")

        import tcf.models  # noqa: F401  (ensure every model is registered on Base.metadata)

        conn = engine.connect()
        try:
            conn.exec_driver_sql(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
            conn.exec_driver_sql(f'SET search_path TO "{schema}"')
            Base.metadata.create_all(bind=conn)
            for table in CONTENT_TABLES:
                conn.exec_driver_sql(_copy_content_sql(schema, table))
            conn.exec_driver_sql("SET search_path TO public")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            with contextlib.suppress(Exception):
                conn.exec_driver_sql("SET search_path TO public")
            conn.close()
        _READY_SCHEMAS.add(cache_key)


def set_space_cookie(response: Response, space_id: str) -> None:
    response.set_cookie(
        key=SPACE_COOKIE,
        value=space_id,
        max_age=365 * 24 * 3600,
        path="/",
        samesite="lax",
    )


class SpaceOut(BaseModel):
    multi_user: bool
    space_id: str | None = None


class SpaceSwitchIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    space_id: str

    @field_validator("space_id", mode="before")
    @classmethod
    def _lower(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


@router.get("/spaces/current", response_model=SpaceOut)
def current_space(request: Request, settings: SettingsDep) -> SpaceOut:
    space_id: str | None = getattr(request.state, "space_schema", None)
    return SpaceOut(multi_user=settings.multi_user, space_id=space_id)


@router.post("/spaces/switch", response_model=SpaceOut)
def switch_space(
    body: SpaceSwitchIn, request: Request, response: Response, settings: SettingsDep
) -> SpaceOut:
    if not settings.multi_user:
        raise HTTPException(400, "Chế độ nhiều hồ sơ chưa được bật trên máy chủ này.")
    if not is_valid_space(body.space_id):
        raise HTTPException(422, "Mã hồ sơ không đúng định dạng (ví dụ: u_a1b2c3d4e5).")
    engine = getattr(request.app.state, "engine", None) or engine_for(settings.database_url)
    ensure_space(engine, body.space_id, allow_create=False, max_spaces=settings.max_spaces)
    set_space_cookie(response, body.space_id)
    return SpaceOut(multi_user=True, space_id=body.space_id)


@router.post("/spaces/new", response_model=SpaceOut)
def create_new_space(
    request: Request, response: Response, settings: SettingsDep
) -> SpaceOut:
    if not settings.multi_user:
        raise HTTPException(400, "Chế độ nhiều hồ sơ chưa được bật trên máy chủ này.")
    engine = getattr(request.app.state, "engine", None) or engine_for(settings.database_url)
    new_id = generate_space_id()
    ensure_space(engine, new_id, allow_create=True, max_spaces=settings.max_spaces)
    set_space_cookie(response, new_id)
    return SpaceOut(multi_user=True, space_id=new_id)

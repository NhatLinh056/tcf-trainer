"""FastAPI application factory."""

import base64
import secrets
from collections.abc import Awaitable, Callable

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Scope

from tcf.backup.router import router as backup_router
from tcf.config import Settings, get_settings
from tcf.content.router import router as content_router
from tcf.db import engine_for
from tcf.dictation.router import router as dictation_router
from tcf.exam.router import router as exam_router
from tcf.path.router import router as path_router
from tcf.planner.router import router as planner_router
from tcf.practice.router import router as practice_router
from tcf.profile.router import router as profile_router
from tcf.spaces import (
    SPACE_COOKIE,
    SPACE_HEADER,
    ensure_space,
    generate_space_id,
    is_valid_space,
    schema_exists,
    set_space_cookie,
)
from tcf.spaces import router as spaces_router
from tcf.vocab.router import router as vocab_router

_SPACE_SKIP_PATHS = frozenset({"/api/health", "/api/spaces/switch", "/api/spaces/new"})


class _HashedAssets(StaticFiles):
    """Vite puts a content hash in every asset name, so a cached copy never goes stale."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def _check_basic_auth(request: Request, password: str) -> bool:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("basic "):
        return False
    try:
        decoded = base64.b64decode(auth[6:].strip()).decode("utf-8")
    except Exception:
        return False
    if ":" not in decoded:
        return False
    _user, supplied = decoded.split(":", 1)
    return secrets.compare_digest(supplied, password)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="TCF Trainer API")
    app.state.engine = engine_for(settings.database_url)
    app.add_middleware(GZipMiddleware, minimum_size=1024)  # skips audio and byte ranges

    if settings.app_password:
        app_password = settings.app_password

        @app.middleware("http")
        async def basic_auth_middleware(
            request: Request,
            call_next: Callable[[Request], Awaitable[Response]],
        ) -> Response:
            if request.url.path == "/api/health":
                return await call_next(request)
            if not _check_basic_auth(request, app_password):
                return Response(
                    content="Authentication required",
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="TCF Trainer"'},
                )
            return await call_next(request)

    if settings.multi_user:

        @app.middleware("http")
        async def space_middleware(
            request: Request,
            call_next: Callable[[Request], Awaitable[Response]],
        ) -> Response:
            path = request.url.path
            if not path.startswith("/api/") or path in _SPACE_SKIP_PATHS:
                return await call_next(request)

            engine = app.state.engine
            candidate = (
                request.headers.get(SPACE_HEADER) or request.cookies.get(SPACE_COOKIE) or ""
            ).strip().lower()
            issued_new = False
            if is_valid_space(candidate) and schema_exists(engine, candidate):
                space_id = candidate
                ensure_space(engine, space_id, allow_create=False, max_spaces=settings.max_spaces)
            else:
                space_id = generate_space_id()
                try:
                    ensure_space(
                        engine,
                        space_id,
                        allow_create=True,
                        max_spaces=settings.max_spaces,
                    )
                except Exception as exc:
                    detail = getattr(exc, "detail", str(exc))
                    status = getattr(exc, "status_code", 500)
                    return JSONResponse({"detail": detail}, status_code=status)
                issued_new = True

            request.state.space_schema = space_id
            response = await call_next(request)
            if issued_new:
                set_space_cookie(response, space_id)
            return response

    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for feature in (
        spaces_router, content_router, practice_router, dictation_router, vocab_router,
        profile_router, planner_router, path_router, exam_router, backup_router,
    ):
        api.include_router(feature)
    app.include_router(api)

    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/audio", StaticFiles(directory=settings.audio_dir), name="audio")

    if settings.static_dir is not None and (settings.static_dir / "index.html").is_file():
        static_root = settings.static_dir.resolve()
        assets_dir = static_root / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", _HashedAssets(directory=assets_dir), name="assets")
        index_file = static_root / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> Response:
            if full_path.startswith(("api/", "audio/")) or full_path in ("api", "audio"):
                return JSONResponse({"detail": "Not found"}, status_code=404)
            if full_path:
                candidate = (static_root / full_path).resolve()
                if candidate.is_relative_to(static_root) and candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(index_file, headers={"Cache-Control": "no-cache"})

    if settings is not get_settings():
        app.dependency_overrides[get_settings] = lambda: settings
    return app


app = create_app()

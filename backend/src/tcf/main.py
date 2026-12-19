"""FastAPI application factory."""

from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles

from tcf.backup.router import router as backup_router
from tcf.config import Settings, get_settings
from tcf.content.router import router as content_router
from tcf.dictation.router import router as dictation_router
from tcf.exam.router import router as exam_router
from tcf.path.router import router as path_router
from tcf.planner.router import router as planner_router
from tcf.practice.router import router as practice_router
from tcf.profile.router import router as profile_router
from tcf.vocab.router import router as vocab_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="TCF Trainer API")
    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for feature in (
        content_router, practice_router, dictation_router, vocab_router, profile_router,
        planner_router, path_router, exam_router, backup_router,
    ):
        api.include_router(feature)
    app.include_router(api)

    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/audio", StaticFiles(directory=settings.audio_dir), name="audio")
    if settings is not get_settings():
        app.dependency_overrides[get_settings] = lambda: settings
    return app


app = create_app()

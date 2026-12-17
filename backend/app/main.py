"""KnowFlow HTTP API."""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core import rate_limit
from app.db.session import SessionLocal, init_db
from app.services.accounts import ensure_admin

logger = logging.getLogger(__name__)


def configure_tracing() -> None:
    settings = get_settings()
    if not settings.langsmith_api_key:
        return
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.require_production_secret()
    Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
    init_db()
    db = SessionLocal()
    try:
        ensure_admin(db)
    finally:
        db.close()
    rate_limit.configure_limiter()
    configure_tracing()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.require_production_secret()
    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def limit_requests(request: Request, call_next):
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            host = request.client.host if request.client else "unknown"
            if not rate_limit.limiter.allow(f"ip:{host}", get_settings().rate_limit_per_minute):
                return JSONResponse(status_code=429, content={"detail": "Too many requests"})
        return await call_next(request)

    app.include_router(api_router, prefix="/api")
    _mount_web(app)

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return app


def _mount_web(app: FastAPI) -> None:
    dist = Path(os.environ.get("KNOWFLOW_WEB_DIST", ""))
    if not dist.is_dir():
        return
    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False, response_model=None)
    def web(full_path: str) -> FileResponse | JSONResponse:
        if full_path == "api" or full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        candidate = dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


app = create_app()

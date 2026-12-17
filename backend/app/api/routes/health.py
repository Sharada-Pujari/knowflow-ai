"""Liveness, including the database when it can be reached."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.session import check_database
from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


def _redis_check() -> str:
    settings = get_settings()
    if not settings.redis_url:
        return "skipped"
    try:
        import redis

        client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)
        client.ping()
        return "ok"
    except Exception:
        return "error"


def _qdrant_check() -> str:
    settings = get_settings()
    if settings.qdrant_mode == "memory":
        return "memory"
    if settings.qdrant_mode == "remote" and not settings.qdrant_url:
        return "skipped"
    try:
        from app.services.vectorstore import get_qdrant

        get_qdrant().get_collections()
        return "ok"
    except Exception:
        return "error"


@router.get("/health", response_model=HealthResponse)
def health() -> JSONResponse:
    settings = get_settings()
    checks = {
        "api": "ok",
        "database": check_database(),
        "redis": _redis_check(),
        "qdrant": _qdrant_check(),
        "embeddings": settings.embedding_backend,
    }
    if checks["database"] != "ok":
        status = "error"
        code = 503
    elif checks["redis"] == "error" or checks["qdrant"] == "error":
        status = "degraded"
        code = 200
    else:
        status = "ok"
        code = 200
    body = HealthResponse(
        status=status,
        version=settings.app_version,
        environment=settings.environment,
        checks=checks,
    )
    return JSONResponse(status_code=code, content=body.model_dump())

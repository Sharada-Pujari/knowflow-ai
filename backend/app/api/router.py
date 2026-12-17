"""API routes mounted under /api."""

from fastapi import APIRouter

from app.api.routes.analytics import router as analytics_router
from app.api.routes.approvals import router as approvals_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.documents import router as documents_router
from app.api.routes.health import router as health_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(documents_router)
api_router.include_router(approvals_router)
api_router.include_router(analytics_router)
api_router.include_router(chat_router)
api_router.include_router(dashboard_router)

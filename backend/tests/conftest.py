"""Isolated settings and a fresh database for every test."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "test"
DATA.mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{(DATA / 'test.db').as_posix()}"
os.environ["DATA_DIR"] = str(DATA)
os.environ["JWT_SECRET"] = "test-secret-not-for-production-key"
os.environ["EMBEDDING_BACKEND"] = "hashing"
os.environ["QDRANT_MODE"] = "memory"
os.environ["RERANK_ENABLED"] = "false"
os.environ["RATE_LIMIT_PER_MINUTE"] = "1000"
os.environ["ENVIRONMENT"] = "test"
os.environ["LLM_BASE_URL"] = ""
os.environ["LLM_API_KEY"] = ""
os.environ["LLM_MODEL"] = ""
os.environ["ADMIN_EMAIL"] = "ada@example.com"
os.environ["ADMIN_PASSWORD"] = "password123"
os.environ["ADMIN_NAME"] = "Ada"
os.environ["ADMIN_DEPARTMENT"] = "HR"

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import reset_limiter
from app.db.session import reset_database
from app.main import app
from app.services.assistant import reset_graph
from app.services.embeddings import reset_embedder
from app.services.retrieval import reset_reranker
from app.services.vectorstore import reset_qdrant


@pytest.fixture(autouse=True)
def _fresh_state():
    get_settings.cache_clear()
    reset_database()
    reset_qdrant()
    reset_embedder()
    reset_reranker()
    reset_limiter()
    reset_graph()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_and_login(client: TestClient, email: str, name: str = "Ada", role: str | None = None, department: str = "General"):
    if email.lower() == os.environ["ADMIN_EMAIL"].lower() and role in (None, "admin"):
        logged = client.post("/api/auth/login", json={"email": email, "password": "password123"})
        assert logged.status_code == 200, logged.text
        return {"Authorization": f"Bearer {logged.json()['access_token']}"}
    admin = client.post(
        "/api/auth/login",
        json={"email": os.environ["ADMIN_EMAIL"], "password": os.environ["ADMIN_PASSWORD"]},
    )
    assert admin.status_code == 200, admin.text
    payload = {"email": email, "name": name, "password": "password123", "department": department}
    if role:
        payload["role"] = role
    created = client.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {admin.json()['access_token']}"},
        json=payload,
    )
    assert created.status_code == 201, created.text
    return {"Authorization": f"Bearer {created.json()['access_token']}"}

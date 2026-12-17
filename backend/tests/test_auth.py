"""Accounts, roles, and request limits."""

from app.core.config import get_settings
from app.core.rate_limit import MemoryRateLimiter


def test_first_user_is_admin_and_second_user_is_isolated(client) -> None:
    admin = client.post(
        "/api/auth/register",
        json={"email": "ada@example.com", "name": "Ada", "password": "password123", "department": "HR"},
    )
    assert admin.status_code == 201
    assert admin.json()["user"]["role"] == "admin"

    blocked = client.post(
        "/api/auth/register",
        json={"email": "bea@example.com", "name": "Bea", "password": "password123"},
    )
    assert blocked.status_code == 403

    created = client.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {admin.json()['access_token']}"},
        json={"email": "bea@example.com", "name": "Bea", "password": "password123", "role": "employee", "department": "Sales"},
    )
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "employee"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {created.json()['access_token']}"})
    assert me.json()["email"] == "bea@example.com"
    assert client.get("/api/auth/audit", headers={"Authorization": f"Bearer {created.json()['access_token']}"}).status_code == 403
    assert client.get("/api/auth/audit", headers={"Authorization": f"Bearer {admin.json()['access_token']}"}).status_code == 200


def test_login_rejects_a_wrong_password(client) -> None:
    client.post(
        "/api/auth/register",
        json={"email": "ada@example.com", "name": "Ada", "password": "password123"},
    )
    response = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "nope-nope"})
    assert response.status_code == 401


def test_short_password_is_rejected(client) -> None:
    response = client.post(
        "/api/auth/register",
        json={"email": "ada@example.com", "name": "Ada", "password": "short"},
    )
    assert response.status_code == 422


def test_memory_rate_limiter_blocks_the_third_call() -> None:
    limiter = MemoryRateLimiter()
    assert limiter.allow("ip:test", 2) is True
    assert limiter.allow("ip:test", 2) is True
    assert limiter.allow("ip:test", 2) is False


def test_api_rate_limit(client, monkeypatch) -> None:
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/documents").status_code == 429

"""Accounts, roles, and request limits."""

from app.core.config import get_settings
from app.core.rate_limit import MemoryRateLimiter


def test_configured_admin_approves_an_employee_request(client) -> None:
    admin = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "password123"})
    assert admin.status_code == 200
    assert admin.json()["user"]["role"] == "admin"
    token = admin.json()["access_token"]

    requested = client.post(
        "/api/auth/register",
        json={"email": "bea@example.com", "name": "Bea", "password": "password123", "role": "admin", "department": "Sales"},
    )
    assert requested.status_code == 201
    assert requested.json()["status"] == "pending"
    assert "access_token" not in requested.json()

    waiting = client.post("/api/auth/login", json={"email": "bea@example.com", "password": "password123"})
    assert waiting.status_code == 403

    people = client.get("/api/auth/users", headers={"Authorization": f"Bearer {token}"})
    bea = next(person for person in people.json() if person["email"] == "bea@example.com")
    assert bea["role"] == "employee"
    approved = client.post(f"/api/auth/users/{bea['id']}/approve", headers={"Authorization": f"Bearer {token}"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"
    assert approved.json()["department"] == "Sales"

    signed_in = client.post("/api/auth/login", json={"email": "bea@example.com", "password": "password123"})
    assert signed_in.status_code == 200
    employee_token = signed_in.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {employee_token}"})
    assert me.json()["email"] == "bea@example.com"
    assert client.get("/api/auth/audit", headers={"Authorization": f"Bearer {employee_token}"}).status_code == 403
    assert client.get("/api/auth/audit", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    created = client.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"email": "cy@example.com", "name": "Cy", "password": "password123", "role": "employee", "department": "Sales"},
    )
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "employee"
    assert created.json()["user"]["status"] == "active"


def test_admin_can_change_department_before_approval(client) -> None:
    admin = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "password123"})
    token = admin.json()["access_token"]
    requested = client.post(
        "/api/auth/register",
        json={"email": "nia@example.com", "name": "Nia", "password": "password123", "department": "HR"},
    )
    assert requested.status_code == 201
    people = client.get("/api/auth/users", headers={"Authorization": f"Bearer {token}"})
    nia = next(person for person in people.json() if person["email"] == "nia@example.com")
    approved = client.post(
        f"/api/auth/users/{nia['id']}/approve",
        headers={"Authorization": f"Bearer {token}"},
        json={"department": "Finance"},
    )
    assert approved.status_code == 200
    assert approved.json()["department"] == "Finance"
    assert approved.json()["status"] == "active"
    signed_in = client.post("/api/auth/login", json={"email": "nia@example.com", "password": "password123"})
    assert signed_in.json()["user"]["department"] == "Finance"

    unknown = client.post(
        "/api/auth/register",
        json={"email": "nope@example.com", "name": "Nope", "password": "password123", "department": "Kitchen"},
    )
    assert unknown.status_code == 422


def test_login_rejects_a_wrong_password(client) -> None:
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

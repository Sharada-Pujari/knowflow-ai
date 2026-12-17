"""Health endpoint."""


def test_health_ok(client) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["version"]
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["api"] == "ok"


def test_unknown_route(client) -> None:
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404

"""Tests for FastAPI health check, CORS, and centralized exception handling."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from app.core.exceptions import AppError
from app.main import create_app


def test_health_check_connected() -> None:
    app = create_app()
    client = TestClient(app)

    with patch("app.routers.health.check_database_health", return_value=(True, None)):
        response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["database"] == "connected"
    assert body["details"] is None


def test_health_check_disconnected() -> None:
    app = create_app()
    client = TestClient(app)

    with patch(
        "app.routers.health.check_database_health",
        return_value=(False, "OperationalError"),
    ):
        response = client.get("/api/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database"] == "disconnected"
    assert "OperationalError" in body["details"]


def test_cors_headers_for_react_frontend() -> None:
    app = create_app()
    client = TestClient(app)

    with patch("app.routers.health.check_database_health", return_value=(True, None)):
        response = client.get(
            "/api/health",
            headers={"Origin": "http://localhost:5173"},
        )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_centralized_app_error_handler() -> None:
    app = create_app()

    @app.get("/api/_test-error")
    def trigger_error() -> None:
        raise AppError(
            message="Synthetic test failure",
            code="TEST_ERROR",
            status_code=400,
            details={"field": "example"},
        )

    client = TestClient(app)
    response = client.get("/api/_test-error")

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "TEST_ERROR",
            "message": "Synthetic test failure",
            "details": {"field": "example"},
        }
    }

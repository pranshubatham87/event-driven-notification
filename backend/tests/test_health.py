from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.main import app


def test_liveness() -> None:
    with TestClient(app) as client:
        response = client.get("/internal/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_database_failure() -> None:
    session = AsyncMock()
    session.__aenter__.side_effect = RuntimeError("database unavailable")
    with patch("app.api.health.session_factory", return_value=session):
        with TestClient(app) as client:
            response = client.get("/internal/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "unavailable",
        "checks": {"database": "unavailable"},
    }

from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_root_returns_success() -> None:
    response = client.get("/")

    assert response.status_code == 200


def test_root_returns_application_name() -> None:
    response = client.get("/")

    assert response.json()["application"] == "FoodRescue AI"


def test_health_returns_success() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200


def test_health_status_is_healthy() -> None:
    response = client.get("/api/health")

    assert response.json()["status"] == "healthy"


def test_health_returns_application_version() -> None:
    response = client.get("/api/health")

    assert response.json()["version"] == "1.0.0"

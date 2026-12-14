import asyncio
from io import BytesIO

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import SecretStr

from backend.app.config import settings
from backend.app.models.enums import FoodCategory, QuantityUnit
from backend.app.services import food_analyzer_service
from backend.app.services.food_analyzer_service import (
    analyze_food_image,
    map_food_category,
    map_quantity_unit,
)


def _organization() -> dict[str, str]:
    return {
        "name": "Analyzer Restaurant",
        "organization_type": "restaurant",
        "description": "A restaurant.",
        "address": "10 Main Street",
        "city": "Example City",
        "state": "Example State",
        "pincode": "12345",
        "contact_number": "+1-555-0110",
    }


def _register(
    client: TestClient,
    *,
    role: str = "restaurant",
    email: str = "analyzer@example.com",
) -> str:
    payload: dict[str, object] = {
        "full_name": "Analyzer Owner",
        "email": email,
        "password": "secure-password-123",
        "phone": "+1-555-0111",
        "role": role,
    }
    if role == "restaurant":
        payload["organization"] = _organization()
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "secure-password-123"},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _png_bytes() -> bytes:
    image = Image.new("RGB", (20, 20), color=(76, 130, 89))
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


def _gemini_payload(raw: dict[str, object]) -> dict[str, object]:
    import json

    return {
        "candidates": [{
            "content": {
                "parts": [{"text": json.dumps(raw)}]
            }
        }]
    }


def _mock_async_client(monkeypatch: pytest.MonkeyPatch, response: httpx.Response) -> None:
    class MockAsyncClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "MockAsyncClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> httpx.Response:
            return response

    monkeypatch.setattr(food_analyzer_service.httpx, "AsyncClient", MockAsyncClient)


def test_analyze_requires_authentication(client: TestClient) -> None:
    response = client.post(
        "/api/food-analyzer/analyze",
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 401


def test_analyze_requires_restaurant_role(client: TestClient) -> None:
    token = _register(client, role="public", email="analyzer-public@example.com")
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 403


def test_analyze_accepts_valid_image_but_reports_missing_key(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 503
    assert "GEMINI_API_KEY" in response.json()["detail"]


@pytest.mark.parametrize(
    ("filename", "content_type"),
    [
        ("food.gif", "image/gif"),
        ("food.txt", "text/plain"),
    ],
)
def test_analyze_rejects_unsupported_format(
    client: TestClient,
    filename: str,
    content_type: str,
) -> None:
    token = _register(client)
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": (filename, b"not-an-image", content_type)},
    )
    assert response.status_code == 415


def test_analyze_rejects_invalid_image_content(client: TestClient) -> None:
    token = _register(client)
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", b"not-a-real-png", "image/png")},
    )
    assert response.status_code == 422


def test_successful_mocked_ai_response(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))

    raw = {
        "food_name": "Vegetable curry",
        "food_category": "prepared_meals",
        "description": "A tray with mixed vegetables and sauce.",
        "estimated_quantity": 12.5,
        "estimated_unit": "servings",
        "handling_suggestions": "Keep sealed and follow restaurant temperature procedures.",
        "confidence": "medium",
        "uncertainty_notes": "Portion count is visually estimated.",
    }
    response = httpx.Response(
        200,
        json=_gemini_payload(raw),
    )
    _mock_async_client(monkeypatch, response)

    result = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert result.status_code == 200
    body = result.json()
    assert body["food_name"] == "Vegetable curry"
    assert body["food_category"] == "prepared_meals"
    assert body["estimated_quantity"] == "12.5"
    assert body["estimated_unit"] == "servings"
    assert "cannot verify food freshness" in body["safety_warning"].lower()


def test_provider_timeout(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))

    class TimeoutClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "TimeoutClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> httpx.Response:
            raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(food_analyzer_service.httpx, "AsyncClient", TimeoutClient)
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 504


@pytest.mark.parametrize(
    ("provider_status", "expected_status"),
    [(429, 429), (500, 502)],
)
def test_provider_errors_and_rate_limits(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    provider_status: int,
    expected_status: int,
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))
    _mock_async_client(monkeypatch, httpx.Response(provider_status, json={"error": "test"}))
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == expected_status


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"food_name": "Soup"},
        {"unexpected": "shape"},
    ],
)
def test_invalid_or_incomplete_ai_output(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, object],
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))
    response_payload = _gemini_payload(payload) if payload else {
        "candidates": [{"content": {"parts": [{"text": "{}"}]}}]
    }
    _mock_async_client(monkeypatch, httpx.Response(200, json=response_payload))
    response = client.post(
        "/api/food-analyzer/analyze",
        headers=_headers(token),
        files={"file": ("food.png", _png_bytes(), "image/png")},
    )
    assert response.status_code == 502


def test_category_and_unit_mapping() -> None:
    assert map_food_category("Fresh produce") is None
    assert map_food_category("vegetables") == FoodCategory.PRODUCE
    assert map_quantity_unit("kilograms") == QuantityUnit.KG
    assert map_quantity_unit("mystery") is None


def test_null_uncertain_fields_and_safe_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))
    raw = {
        "food_name": None,
        "food_category": "unknown",
        "description": None,
        "estimated_quantity": None,
        "estimated_unit": None,
        "handling_suggestions": "Keep chilled according to restaurant procedures.",
        "confidence": "low",
        "uncertainty_notes": "The contents cannot be identified reliably.",
    }
    _mock_async_client(monkeypatch, httpx.Response(200, json=_gemini_payload(raw)))

    result = asyncio.run(analyze_food_image(_png_bytes(), "image/png"))
    assert result.food_name is None
    assert result.food_category is None
    assert result.estimated_quantity is None
    assert result.estimated_unit is None
    assert result.confidence == "low"
    assert "safety" in result.safety_warning.lower()


def test_output_does_not_forward_certification_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "GEMINI_API_KEY", SecretStr("test-key"))
    raw = {
        "food_name": "Packaged meal",
        "food_category": "packaged",
        "description": "This food is certified safe to eat.",
        "estimated_quantity": None,
        "estimated_unit": None,
        "handling_suggestions": "No allergens or contamination are present.",
        "confidence": "high",
        "uncertainty_notes": "Provider text was unsuitable.",
    }
    _mock_async_client(monkeypatch, httpx.Response(200, json=_gemini_payload(raw)))

    result = asyncio.run(analyze_food_image(_png_bytes(), "image/png"))
    assert result.description is None
    assert result.handling_suggestions is None
    assert "unsupported safety claims" in result.uncertainty_notes

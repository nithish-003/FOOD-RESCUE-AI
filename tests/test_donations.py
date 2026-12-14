from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models.donation import Donation
from backend.app.models.enums import DonationStatus
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.utils.security import create_access_token


def _organization(name: str = "Example Restaurant") -> dict[str, str]:
    return {
        "name": name,
        "organization_type": "restaurant",
        "description": "A neighborhood restaurant.",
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
    email: str = "restaurant@example.com",
) -> str:
    payload: dict[str, object] = {
        "full_name": "Restaurant Owner",
        "email": email,
        "password": "secure-password-123",
        "phone": "+1-555-0111",
        "role": role,
    }
    if role == "restaurant":
        payload["organization"] = _organization(email)
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201

    login_response = client.post(
        "/api/auth/login",
        json={"email": email, "password": "secure-password-123"},
    )
    assert login_response.status_code == 200
    return login_response.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _donation_payload() -> dict[str, object]:
    preparation_time = datetime.now(timezone.utc) + timedelta(hours=1)
    pickup_deadline = preparation_time + timedelta(hours=4)
    return {
        "food_name": "Vegetable curry",
        "description": "Freshly prepared portions.",
        "category": "prepared_meals",
        "quantity": "12.5",
        "unit": "servings",
        "preparation_time": preparation_time.isoformat(),
        "pickup_deadline": pickup_deadline.isoformat(),
        "handling_instructions": "Keep refrigerated.",
        "pickup_address": "10 Main Street, Example City",
    }


def _create_donation(
    client: TestClient,
    token: str,
    payload: dict[str, object] | None = None,
) -> dict[str, object]:
    response = client.post(
        "/api/donations/",
        json=payload or _donation_payload(),
        headers=_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def isolated_upload_dir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    upload_dir = tmp_path / "donation-uploads"
    monkeypatch.setattr(settings, "UPLOAD_DIR", upload_dir)
    yield


def _png_bytes() -> bytes:
    image = Image.new("RGB", (2, 2), color=(56, 120, 74))
    data = BytesIO()
    image.save(data, format="PNG")
    return data.getvalue()


def test_restaurant_can_create_and_list_its_donation(client: TestClient) -> None:
    token = _register(client)

    donation = _create_donation(client, token)
    response = client.get("/api/donations/mine", headers=_headers(token))

    assert donation["status"] == "available"
    assert donation["restaurant_user_id"] > 0
    assert donation["reference"].startswith("FR-")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [donation["id"]]
    assert client.get(
        f"/api/donations/{donation['id']}",
        headers=_headers(token),
    ).status_code == 200


def test_donation_creation_requires_all_fields(client: TestClient) -> None:
    token = _register(client)
    payload = _donation_payload()
    payload.pop("food_name")

    response = client.post(
        "/api/donations/",
        json=payload,
        headers=_headers(token),
    )

    assert response.status_code == 422


@pytest.mark.parametrize("quantity", ["0", "-1", "not-a-number"])
def test_donation_rejects_invalid_quantity(
    client: TestClient,
    quantity: str,
) -> None:
    token = _register(client)
    payload = _donation_payload()
    payload["quantity"] = quantity

    response = client.post(
        "/api/donations/",
        json=payload,
        headers=_headers(token),
    )

    assert response.status_code == 422


def test_donation_rejects_pickup_deadline_before_preparation(
    client: TestClient,
) -> None:
    token = _register(client)
    payload = _donation_payload()
    payload["pickup_deadline"] = payload["preparation_time"]

    response = client.post(
        "/api/donations/",
        json=payload,
        headers=_headers(token),
    )

    assert response.status_code == 422
    assert "Pickup deadline" in response.json()["detail"][0]["msg"]


def test_non_restaurant_cannot_access_donation_endpoints(
    client: TestClient,
) -> None:
    token = _register(client, role="public", email="public@example.com")
    headers = _headers(token)
    list_response = client.get("/api/donations/mine", headers=headers)
    create_response = client.post(
        "/api/donations/",
        json=_donation_payload(),
        headers=headers,
    )

    assert list_response.status_code == 403
    assert create_response.status_code == 403


@pytest.mark.parametrize("organization_type", [None, "ngo"])
def test_restaurant_requires_a_valid_restaurant_organization(
    client: TestClient,
    test_engine: Engine,
    organization_type: str | None,
) -> None:
    with Session(test_engine) as db:
        organization = None
        if organization_type is not None:
            organization = Organization(
                name="Example NGO",
                organization_type=organization_type,
                description="A community organization.",
                address="1 Main Street",
                city="Example City",
                state="Example State",
                pincode="12345",
                contact_number="+1-555-0112",
            )
        user = User(
            full_name="Restaurant without valid organization",
            email=f"invalid-org-{organization_type}@example.com",
            hashed_password="not-used",
            role="restaurant",
            organization=organization,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = create_access_token(user.id)

    response = client.get("/api/donations/mine", headers=_headers(token))

    assert response.status_code == 403


def test_donation_endpoints_require_authentication(client: TestClient) -> None:
    list_response = client.get("/api/donations/mine")
    create_response = client.post("/api/donations/", json=_donation_payload())

    assert list_response.status_code == 401
    assert create_response.status_code == 401


def test_restaurant_cannot_access_another_restaurants_donations(
    client: TestClient,
) -> None:
    owner_token = _register(client)
    other_token = _register(client, email="other-restaurant@example.com")
    donation = _create_donation(client, owner_token)
    other_headers = _headers(other_token)

    assert client.get(
        f"/api/donations/{donation['id']}", headers=other_headers
    ).status_code == 404
    assert client.patch(
        f"/api/donations/{donation['id']}",
        json={"food_name": "Changed by another restaurant"},
        headers=other_headers,
    ).status_code == 404
    assert client.delete(
        f"/api/donations/{donation['id']}", headers=other_headers
    ).status_code == 404
    assert client.get("/api/donations/mine", headers=other_headers).json() == []


def test_restaurant_can_edit_its_available_donation(client: TestClient) -> None:
    token = _register(client)
    donation = _create_donation(client, token)

    response = client.patch(
        f"/api/donations/{donation['id']}",
        json={"food_name": "Fresh vegetable curry", "quantity": "8"},
        headers=_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["food_name"] == "Fresh vegetable curry"
    assert response.json()["quantity"] == "8.00"


def test_partial_edit_still_validates_pickup_deadline(client: TestClient) -> None:
    token = _register(client)
    donation = _create_donation(client, token)
    past_deadline = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()

    response = client.patch(
        f"/api/donations/{donation['id']}",
        json={"pickup_deadline": past_deadline},
        headers=_headers(token),
    )

    assert response.status_code == 422


def test_restaurant_cannot_manually_change_donation_status(
    client: TestClient,
) -> None:
    token = _register(client)
    donation = _create_donation(client, token)

    response = client.patch(
        f"/api/donations/{donation['id']}",
        json={"status": "delivered"},
        headers=_headers(token),
    )

    assert response.status_code == 422


def test_non_available_donation_cannot_be_edited(
    client: TestClient,
    test_engine: Engine,
) -> None:
    token = _register(client)
    donation = _create_donation(client, token)
    with Session(test_engine) as db:
        stored_donation = db.get(Donation, donation["id"])
        assert stored_donation is not None
        stored_donation.status = DonationStatus.ACCEPTED
        db.commit()

    response = client.patch(
        f"/api/donations/{donation['id']}",
        json={"food_name": "Changed food"},
        headers=_headers(token),
    )

    assert response.status_code == 409


def test_cancellation_keeps_record_and_sets_cancelled_status(
    client: TestClient,
) -> None:
    token = _register(client)
    donation = _create_donation(client, token)

    response = client.delete(
        f"/api/donations/{donation['id']}",
        headers=_headers(token),
    )

    assert response.status_code == 204
    listed = client.get("/api/donations/mine", headers=_headers(token))
    assert listed.json()[0]["status"] == "cancelled"


@pytest.mark.parametrize(
    "final_status",
    [DonationStatus.PICKED_UP, DonationStatus.DELIVERED],
)
def test_cannot_cancel_after_pickup_or_delivery(
    client: TestClient,
    test_engine: Engine,
    final_status: DonationStatus,
) -> None:
    token = _register(client)
    donation = _create_donation(client, token)
    with Session(test_engine) as db:
        stored_donation = db.get(Donation, donation["id"])
        assert stored_donation is not None
        stored_donation.status = final_status
        db.commit()

    response = client.delete(
        f"/api/donations/{donation['id']}",
        headers=_headers(token),
    )

    assert response.status_code == 409


def test_restaurant_overview_uses_real_donation_totals(
    client: TestClient,
) -> None:
    token = _register(client)
    _create_donation(client, token)

    response = client.get("/api/donations/overview", headers=_headers(token))

    assert response.status_code == 200
    assert response.json()["restaurant_name"] == "restaurant@example.com"
    assert response.json()["total_donations"] == 1
    assert response.json()["available_donations"] == 1


def test_restaurant_can_upload_and_serve_its_valid_image(
    client: TestClient,
    isolated_upload_dir: None,
) -> None:
    token = _register(client)
    response = client.post(
        "/api/donations/images",
        files={"file": ("food.png", _png_bytes(), "image/png")},
        headers=_headers(token),
    )

    assert response.status_code == 201
    image_path = response.json()["image_path"]
    assert image_path.startswith("u")
    assert ".." not in image_path

    image_response = client.get(
        response.json()["image_url"],
        headers=_headers(token),
    )
    assert image_response.status_code == 200
    assert image_response.headers["content-type"] == "image/png"
    assert image_response.content == _png_bytes()

    payload = _donation_payload()
    payload["image_path"] = image_path
    donation = _create_donation(client, token, payload)
    assert donation["image_url"] == response.json()["image_url"]


def test_uploaded_image_is_not_readable_by_another_restaurant(
    client: TestClient,
    isolated_upload_dir: None,
) -> None:
    owner_token = _register(client)
    other_token = _register(client, email="image-reader@example.com")
    uploaded = client.post(
        "/api/donations/images",
        files={"file": ("food.png", _png_bytes(), "image/png")},
        headers=_headers(owner_token),
    )
    assert uploaded.status_code == 201

    response = client.get(
        uploaded.json()["image_url"],
        headers=_headers(other_token),
    )

    assert response.status_code == 422


def test_image_upload_rejects_extension_mime_mismatch_and_corrupt_content(
    client: TestClient,
    isolated_upload_dir: None,
) -> None:
    token = _register(client)
    headers = _headers(token)

    invalid_extension = client.post(
        "/api/donations/images",
        files={"file": ("food.svg", b"<svg/>", "image/svg+xml")},
        headers=headers,
    )
    mime_mismatch = client.post(
        "/api/donations/images",
        files={"file": ("food.png", _png_bytes(), "image/jpeg")},
        headers=headers,
    )
    corrupt_image = client.post(
        "/api/donations/images",
        files={"file": ("food.png", b"not a PNG", "image/png")},
        headers=headers,
    )

    assert invalid_extension.status_code == 415
    assert mime_mismatch.status_code == 415
    assert corrupt_image.status_code == 422


def test_image_upload_enforces_configured_file_size_limit(
    client: TestClient,
    isolated_upload_dir: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = _register(client)
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE", 8)

    response = client.post(
        "/api/donations/images",
        files={"file": ("food.png", _png_bytes(), "image/png")},
        headers=_headers(token),
    )

    assert response.status_code == 413

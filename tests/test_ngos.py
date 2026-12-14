from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from backend.app.models.donation import Donation
from backend.app.models.enums import DonationStatus
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.services.ngo_service import calculate_match_score
from backend.app.utils.security import create_access_token


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _organization(role: str, name: str) -> dict[str, object]:
    data: dict[str, object] = {
        "name": name,
        "organization_type": role,
        "description": f"{name} organization",
        "address": "10 Main Street",
        "city": "Example City",
        "state": "Example State",
        "pincode": "12345",
        "contact_number": "+1-555-0100",
        "latitude": 12.9716,
        "longitude": 77.5946,
    }
    if role == "ngo":
        data.update({
            "required_categories": ["prepared_meals", "bakery"],
            "demand_quantity": 10,
            "demand_unit": "servings",
            "preferred_pickup_radius_km": 25,
            "is_available": True,
        })
    return data


def _register(client: TestClient, role: str, email: str) -> str:
    name = email.split("@")[0].replace("-", " ").title()
    payload: dict[str, object] = {
        "full_name": name,
        "email": email,
        "password": "secure-password-123",
        "phone": "+1-555-0111",
        "role": role,
    }
    if role in ("restaurant", "ngo"):
        payload["organization"] = _organization(role, name)
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    login = client.post("/api/auth/login", json={
        "email": email,
        "password": "secure-password-123",
    })
    assert login.status_code == 200
    return login.json()["access_token"]


def _create_donation(client: TestClient, token: str, **changes: object) -> dict[str, object]:
    preparation = datetime.now(timezone.utc) + timedelta(hours=1)
    payload: dict[str, object] = {
        "food_name": "Vegetable curry",
        "description": "Freshly prepared portions.",
        "category": "prepared_meals",
        "quantity": "12",
        "unit": "servings",
        "preparation_time": preparation.isoformat(),
        "pickup_deadline": (preparation + timedelta(hours=4)).isoformat(),
        "handling_instructions": "Keep refrigerated.",
        "pickup_address": "10 Main Street, Example City",
    }
    payload.update(changes)
    response = client.post("/api/donations/", json=payload, headers=_headers(token))
    assert response.status_code == 201, response.text
    return response.json()


def test_ngo_role_restrictions_and_available_listing(client: TestClient) -> None:
    restaurant = _register(client, "restaurant", "restaurant@example.com")
    ngo = _register(client, "ngo", "ngo@example.com")
    public = _register(client, "public", "public@example.com")
    donation = _create_donation(client, restaurant)

    assert client.get("/api/ngos/donations/available", headers=_headers(public)).status_code == 403
    response = client.get("/api/ngos/donations/available", headers=_headers(ngo))
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [donation["id"]]


def test_match_score_category_quantity_and_explanations(test_engine: Engine) -> None:
    ngo_org = Organization(
        name="Example NGO",
        organization_type="ngo",
        description="NGO",
        address="Address",
        city="Example City",
        state="State",
        pincode="12345",
        contact_number="123",
        latitude=12.9716,
        longitude=77.5946,
        required_categories='["prepared_meals"]',
        demand_quantity=10,
        demand_unit="servings",
        preferred_pickup_radius_km=25,
        is_available=True,
        is_verified=True,
    )
    restaurant_org = Organization(
        name="Restaurant",
        organization_type="restaurant",
        description="Restaurant",
        address="Address",
        city="Example City",
        state="State",
        pincode="12345",
        contact_number="123",
        latitude=12.9716,
        longitude=77.5946,
    )
    donation = Donation(
        restaurant_user_id=1,
        organization=restaurant_org,
        food_name="Curry",
        description="Food",
        category="prepared_meals",
        quantity=12,
        unit="servings",
        preparation_time=datetime.now(timezone.utc),
        pickup_deadline=datetime.now(timezone.utc) + timedelta(hours=8),
        handling_instructions="Chill",
        pickup_address="10 Main Street",
    )
    score, explanations = calculate_match_score(donation, ngo_org)
    assert score >= 80
    assert any("category" in text.lower() for text in explanations)
    assert any("quantity" in text.lower() or "demand" in text.lower() for text in explanations)


def test_accept_reject_duplicate_prevention_and_ownership(client: TestClient) -> None:
    restaurant = _register(client, "restaurant", "restaurant@example.com")
    ngo1 = _register(client, "ngo", "ngo1@example.com")
    ngo2 = _register(client, "ngo", "ngo2@example.com")
    donation = _create_donation(client, restaurant)

    matched = client.get("/api/ngos/donations/matched", headers=_headers(ngo1))
    assert matched.status_code == 200
    accept1 = client.post(f"/api/ngos/donations/{donation['id']}/accept", headers=_headers(ngo1))
    assert accept1.status_code == 200
    accept2 = client.post(f"/api/ngos/donations/{donation['id']}/accept", headers=_headers(ngo2))
    assert accept2.status_code == 409

    restaurant_view = client.get(f"/api/donations/{donation['id']}", headers=_headers(restaurant))
    assert restaurant_view.status_code == 200
    assert restaurant_view.json()["accepted_ngo_organization_id"] is not None

    own = client.get("/api/ngos/donations/accepted", headers=_headers(ngo1))
    assert own.status_code == 200
    assert len(own.json()) == 1
    other = client.get("/api/ngos/donations/accepted", headers=_headers(ngo2))
    assert other.json() == []

    reject = client.post(f"/api/ngos/donations/{donation['id']}/reject", headers=_headers(ngo1))
    assert reject.status_code == 409


def test_expired_and_cancelled_donations_cannot_be_accepted(
    client: TestClient,
    test_engine: Engine,
) -> None:
    restaurant = _register(client, "restaurant", "restaurant@example.com")
    ngo = _register(client, "ngo", "ngo@example.com")
    donation = _create_donation(client, restaurant)
    with Session(test_engine) as db:
        stored = db.get(Donation, donation["id"])
        assert stored is not None
        stored.status = DonationStatus.CANCELLED
        db.commit()
    cancelled = client.post(
        f"/api/ngos/donations/{donation['id']}/accept",
        headers=_headers(ngo),
    )
    assert cancelled.status_code == 409

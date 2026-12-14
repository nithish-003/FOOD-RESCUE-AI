from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from backend.app.models.delivery import DeliveryTask
from backend.app.models.donation import Donation
from backend.app.models.enums import DeliveryTaskStatus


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
            "required_categories": ["prepared_meals"],
            "demand_quantity": 5,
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


def _create_accepted_donation(client: TestClient) -> tuple[str, str, dict[str, object], dict[str, object]]:
    restaurant = _register(client, "restaurant", "volunteer-restaurant@example.com")
    ngo = _register(client, "ngo", "volunteer-ngo@example.com")
    preparation = datetime.now(timezone.utc) + timedelta(hours=1)
    payload = {
        "food_name": "Rice bowls",
        "description": "Fresh prepared meals.",
        "category": "prepared_meals",
        "quantity": "12",
        "unit": "servings",
        "preparation_time": preparation.isoformat(),
        "pickup_deadline": (preparation + timedelta(hours=5)).isoformat(),
        "handling_instructions": "Keep warm.",
        "pickup_address": "10 Main Street, Example City",
    }
    created = client.post(
        "/api/donations/",
        json=payload,
        headers=_headers(restaurant),
    )
    assert created.status_code == 201, created.text
    donation = created.json()
    accepted = client.post(
        f"/api/ngos/donations/{donation['id']}/accept",
        headers=_headers(ngo),
    )
    assert accepted.status_code == 200, accepted.text
    return restaurant, ngo, donation, accepted.json()


def test_volunteer_role_and_available_task_listing(client: TestClient) -> None:
    restaurant, _, _, _ = _create_accepted_donation(client)
    volunteer = _register(client, "volunteer", "volunteer1@example.com")
    public = _register(client, "public", "volunteer-public@example.com")

    forbidden = client.get("/api/volunteers/tasks/available", headers=_headers(public))
    assert forbidden.status_code == 403
    response = client.get("/api/volunteers/tasks/available", headers=_headers(volunteer))
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["pickup_address"] == "10 Main Street, Example City"
    assert response.json()[0]["restaurant_name"]
    assert response.json()[0]["ngo_name"]


def test_accept_duplicate_prevention_ownership_and_decline(client: TestClient) -> None:
    _, _, _, _ = _create_accepted_donation(client)
    volunteer1 = _register(client, "volunteer", "volunteer1@example.com")
    volunteer2 = _register(client, "volunteer", "volunteer2@example.com")

    available = client.get("/api/volunteers/tasks/available", headers=_headers(volunteer1)).json()
    task_id = available[0]["id"]
    first = client.post(f"/api/volunteers/tasks/{task_id}/accept", headers=_headers(volunteer1))
    assert first.status_code == 200
    second = client.post(f"/api/volunteers/tasks/{task_id}/accept", headers=_headers(volunteer2))
    assert second.status_code == 409

    own = client.get("/api/volunteers/tasks/assigned", headers=_headers(volunteer1))
    assert own.status_code == 200
    assert len(own.json()) == 1
    other = client.get("/api/volunteers/tasks/assigned", headers=_headers(volunteer2))
    assert other.json() == []
    assert client.get(
        f"/api/volunteers/tasks/{task_id}",
        headers=_headers(volunteer2),
    ).status_code == 404


def test_decline_keeps_task_available_to_other_volunteers(client: TestClient) -> None:
    _create_accepted_donation(client)
    volunteer1 = _register(client, "volunteer", "volunteer1@example.com")
    volunteer2 = _register(client, "volunteer", "volunteer2@example.com")
    task_id = client.get(
        "/api/volunteers/tasks/available",
        headers=_headers(volunteer1),
    ).json()[0]["id"]

    declined = client.post(
        f"/api/volunteers/tasks/{task_id}/decline",
        headers=_headers(volunteer1),
    )
    assert declined.status_code == 200
    assert client.get(
        "/api/volunteers/tasks/available",
        headers=_headers(volunteer1),
    ).json() == []
    assert len(client.get(
        "/api/volunteers/tasks/available",
        headers=_headers(volunteer2),
    ).json()) == 1


def test_pickup_delivery_confirmation_and_invalid_transition(client: TestClient) -> None:
    restaurant, ngo, donation, _ = _create_accepted_donation(client)
    volunteer = _register(client, "volunteer", "volunteer1@example.com")
    task_id = client.get(
        "/api/volunteers/tasks/available",
        headers=_headers(volunteer),
    ).json()[0]["id"]
    accepted = client.post(
        f"/api/volunteers/tasks/{task_id}/accept",
        headers=_headers(volunteer),
    )
    assert accepted.status_code == 200

    invalid_delivery = client.patch(
        f"/api/volunteers/tasks/{task_id}/status",
        json={"status": "delivered", "confirmation": "Too early"},
        headers=_headers(volunteer),
    )
    assert invalid_delivery.status_code == 409

    pickup = client.patch(
        f"/api/volunteers/tasks/{task_id}/status",
        json={"status": "picked_up", "confirmation": "Collected at restaurant"},
        headers=_headers(volunteer),
    )
    assert pickup.status_code == 200
    assert pickup.json()["status"] == "picked_up"
    assert pickup.json()["picked_up_at"]

    delivered = client.patch(
        f"/api/volunteers/tasks/{task_id}/status",
        json={"status": "delivered", "confirmation": "Delivered to NGO"},
        headers=_headers(volunteer),
    )
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "delivered"
    assert delivered.json()["delivered_at"]

    confirmed = client.post(
        f"/api/ngos/donations/{donation['id']}/confirm",
        json={"confirmation": "Food received"},
        headers=_headers(ngo),
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmed_at"]

    restaurant_view = client.get(
        f"/api/donations/{donation['id']}",
        headers=_headers(restaurant),
    )
    assert restaurant_view.status_code == 200
    assert restaurant_view.json()["status"] == "delivered"
    assert restaurant_view.json()["volunteer_name"]


def test_full_delivery_lifecycle_updates_statuses_and_confirmed_impact(
    client: TestClient,
) -> None:
    restaurant, ngo, donation, accepted = _create_accepted_donation(client)
    assert accepted["status"] == "accepted"

    ngo_view = client.get(
        f"/api/ngos/donations/{donation['id']}",
        headers=_headers(ngo),
    )
    assert ngo_view.status_code == 200

    volunteer = _register(client, "volunteer", "lifecycle-volunteer@example.com")
    task_id = client.get(
        "/api/volunteers/tasks/available",
        headers=_headers(volunteer),
    ).json()[0]["id"]

    assigned = client.post(
        f"/api/volunteers/tasks/{task_id}/accept",
        headers=_headers(volunteer),
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "assigned"
    restaurant_assigned = client.get(
        f"/api/donations/{donation['id']}",
        headers=_headers(restaurant),
    )
    assert restaurant_assigned.json()["status"] == "volunteer_assigned"
    assert restaurant_assigned.json()["volunteer_name"]

    picked_up = client.patch(
        f"/api/volunteers/tasks/{task_id}/status",
        json={"status": "picked_up", "confirmation": "Pickup confirmed"},
        headers=_headers(volunteer),
    )
    assert picked_up.status_code == 200
    assert picked_up.json()["picked_up_at"]

    delivered = client.patch(
        f"/api/volunteers/tasks/{task_id}/status",
        json={"status": "delivered", "confirmation": "Delivery confirmed"},
        headers=_headers(volunteer),
    )
    assert delivered.status_code == 200
    assert delivered.json()["delivered_at"]

    confirmed = client.post(
        f"/api/ngos/donations/{donation['id']}/confirm",
        json={"confirmation": "Receipt confirmed"},
        headers=_headers(ngo),
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"
    assert confirmed.json()["confirmed_at"]

    impact = client.get("/api/public/impact")
    assert impact.status_code == 200
    assert impact.json()["completed_donations"] >= 1
    assert impact.json()["estimated_meals_served"] >= 12

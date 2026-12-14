from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from backend.app.models.delivery import DeliveryTask
from backend.app.models.donation import Donation
from backend.app.models.enums import DeliveryTaskStatus, DonationStatus
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.utils.security import create_access_token, hash_password


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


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
        payload["organization"] = {
            "name": name,
            "organization_type": role,
            "description": f"{name} community organization",
            "address": "Secret private address",
            "city": "Example City",
            "state": "Example State",
            "pincode": "12345",
            "contact_number": "+1-555-0199",
            "is_available": True,
        }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    login = client.post("/api/auth/login", json={
        "email": email,
        "password": "secure-password-123",
    })
    assert login.status_code == 200
    return login.json()["access_token"]


def _admin_token(test_engine: Engine) -> str:
    with Session(test_engine) as db:
        admin = db.scalar(
            __import__("sqlalchemy").select(User).where(User.email == "admin@example.com")
        )
        if admin is None:
            admin = User(
                full_name="Platform Admin",
                email="admin@example.com",
                hashed_password=hash_password("secure-password-123"),
                role="admin",
                is_active=True,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
        return create_access_token(admin.id)


def test_public_listing_empty_state_and_safe_donation_detail(client: TestClient) -> None:
    donations = client.get("/api/public/donations")
    assert donations.status_code == 200
    assert donations.json()["items"] == []
    assert donations.json()["total"] == 0

    restaurant = _register(client, "restaurant", "platform-restaurant@example.com")
    deadline = datetime.now(timezone.utc) + timedelta(hours=4)
    response = client.post(
        "/api/donations/",
        json={
            "food_name": "Public meal",
            "description": "Available to public.",
            "category": "prepared_meals",
            "quantity": "20",
            "unit": "servings",
            "preparation_time": datetime.now(timezone.utc).isoformat(),
            "pickup_deadline": deadline.isoformat(),
            "handling_instructions": "Keep warm.",
            "pickup_address": "Example pickup location",
        },
        headers=_headers(restaurant),
    )
    assert response.status_code == 201
    donation_id = response.json()["id"]

    listed = client.get("/api/public/donations?category=prepared_meals&location=Example")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 1
    detail = client.get(f"/api/public/donations/{donation_id}")
    assert detail.status_code == 200
    assert "pickup_address" not in detail.json()
    assert "handling_instructions" not in detail.json()
    assert "restaurant_user_id" not in detail.json()


def test_public_ngos_hide_private_contact_and_address(client: TestClient) -> None:
    _register(client, "ngo", "public-ngo@example.com")
    listed = client.get("/api/public/ngos")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    ngo = listed.json()["items"][0]
    assert "address" not in ngo
    assert "contact_number" not in ngo
    detail = client.get(f"/api/public/ngos/{ngo['id']}")
    assert detail.status_code == 200
    assert "address" not in detail.json()
    assert "contact_number" not in detail.json()


def test_impact_empty_and_confirmed_only(client: TestClient, test_engine: Engine) -> None:
    impact = client.get("/api/public/impact")
    assert impact.status_code == 200
    assert impact.json()["completed_donations"] == 0
    assert impact.json()["estimated_meals_served"] == 0

    with Session(test_engine) as db:
        restaurant_org = Organization(
            name="Impact Restaurant",
            organization_type="restaurant",
            description="Restaurant",
            address="Private",
            city="City",
            state="State",
            pincode="123",
            contact_number="123",
        )
        ngo_org = Organization(
            name="Impact NGO",
            organization_type="ngo",
            description="NGO",
            address="Private",
            city="City",
            state="State",
            pincode="123",
            contact_number="123",
        )
        restaurant = User(
            full_name="Impact Restaurant",
            email="impact-restaurant@example.com",
            hashed_password="unused",
            role="restaurant",
            organization=restaurant_org,
        )
        volunteer = User(
            full_name="Impact Volunteer",
            email="impact-volunteer@example.com",
            hashed_password="unused",
            role="volunteer",
        )
        db.add_all([restaurant, ngo_org, volunteer])
        db.commit()
        db.refresh(restaurant_org)
        db.refresh(ngo_org)
        db.refresh(volunteer)
        now = datetime.now(timezone.utc)
        donation = Donation(
            restaurant_user_id=restaurant.id,
            organization_id=restaurant_org.id,
            accepted_ngo_organization_id=ngo_org.id,
            food_name="Confirmed meals",
            description="Confirmed",
            category="prepared_meals",
            quantity=20,
            unit="servings",
            preparation_time=now - timedelta(hours=1),
            pickup_deadline=now + timedelta(hours=2),
            handling_instructions="Keep warm",
            pickup_address="Private",
            status=DonationStatus.DELIVERED,
        )
        db.add(donation)
        db.commit()
        db.refresh(donation)
        db.add(DeliveryTask(
            donation_id=donation.id,
            volunteer_user_id=volunteer.id,
            status=DeliveryTaskStatus.CONFIRMED,
            confirmed_at=now,
        ))
        db.commit()

    impact = client.get("/api/public/impact")
    assert impact.status_code == 200
    assert impact.json()["completed_donations"] == 1
    assert impact.json()["ngos_helped"] == 1
    assert impact.json()["estimated_meals_served"] == 20
    assert "Estimated meals" in impact.json()["meals_estimate_formula"]


def test_admin_authorization_overview_users_moderation(client: TestClient, test_engine: Engine) -> None:
    public = _register(client, "public", "admin-test-public@example.com")
    admin_token = _admin_token(test_engine)

    assert client.get("/api/admin/overview").status_code == 401
    assert client.get("/api/admin/overview", headers=_headers(public)).status_code == 403

    overview = client.get("/api/admin/overview", headers=_headers(admin_token))
    assert overview.status_code == 200
    assert overview.json()["total_users"] >= 1

    users = client.get("/api/admin/users?page=1&page_size=20", headers=_headers(admin_token))
    assert users.status_code == 200
    public_row = next(item for item in users.json()["items"] if item["email"] == "admin-test-public@example.com")
    updated = client.patch(
        f"/api/admin/users/{public_row['id']}/active",
        json={"is_active": False},
        headers=_headers(admin_token),
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False


def test_admin_donation_moderation_and_pagination(client: TestClient, test_engine: Engine) -> None:
    admin_token = _admin_token(test_engine)
    restaurant = _register(client, "restaurant", "moderation-restaurant@example.com")
    created = client.post(
        "/api/donations/",
        json={
            "food_name": "Moderated food",
            "description": "Test moderation.",
            "category": "bakery",
            "quantity": "5",
            "unit": "boxes",
            "preparation_time": datetime.now(timezone.utc).isoformat(),
            "pickup_deadline": (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat(),
            "handling_instructions": "Keep dry.",
            "pickup_address": "Private pickup",
        },
        headers=_headers(restaurant),
    )
    assert created.status_code == 201

    listing = client.get("/api/admin/donations?page=1&page_size=10", headers=_headers(admin_token))
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1

    moderation = client.patch(
        f"/api/admin/donations/{created.json()['id']}/moderate",
        json={"status": "cancelled"},
        headers=_headers(admin_token),
    )
    assert moderation.status_code == 200
    assert moderation.json()["status"] == "cancelled"

    invalid = client.patch(
        f"/api/admin/donations/{created.json()['id']}/moderate",
        json={"status": "delivered"},
        headers=_headers(admin_token),
    )
    assert invalid.status_code == 422

    assert client.get("/api/admin/users?page=0", headers=_headers(admin_token)).status_code == 422

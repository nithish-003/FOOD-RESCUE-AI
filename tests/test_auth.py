from types import SimpleNamespace

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from backend.app.models.enums import UserRole
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.auth import AdminCreateRequest
from backend.app.services.auth_service import create_initial_admin
from backend.app.utils.dependencies import get_current_user, require_roles


def _organization(role: str) -> dict[str, object]:
    return {
        "name": f"{role.title()} Example",
        "organization_type": role,
        "description": "A local organization.",
        "address": "1 Main Street",
        "city": "Example City",
        "state": "Example State",
        "pincode": "12345",
        "latitude": 12.5,
        "longitude": 77.5,
        "contact_number": "+1-555-0100",
    }


def _register(
    client: TestClient,
    role: str = "public",
    email: str = "person@example.com",
) -> dict:
    payload: dict[str, object] = {
        "full_name": "Example Person",
        "email": email,
        "password": "secure-password-123",
        "phone": "+1-555-0101",
        "role": role,
    }
    if role in ("restaurant", "ngo"):
        payload["organization"] = _organization(role)
    return client.post("/api/auth/register", json=payload)


def test_public_user_registration_succeeds(client: TestClient) -> None:
    response = _register(client)

    assert response.status_code == 201
    assert response.json()["role"] == "public"
    assert response.json()["organization_id"] is None


def test_restaurant_registration_creates_organization(client: TestClient) -> None:
    response = _register(client, role="restaurant")

    assert response.status_code == 201
    assert response.json()["organization_id"] is not None


def test_ngo_registration_creates_organization(client: TestClient) -> None:
    response = _register(client, role="ngo")

    assert response.status_code == 201
    assert response.json()["organization_id"] is not None


def test_volunteer_registration_does_not_require_organization(
    client: TestClient,
) -> None:
    response = _register(client, role="volunteer")

    assert response.status_code == 201
    assert response.json()["role"] == "volunteer"
    assert response.json()["organization_id"] is None


def test_duplicate_email_registration_is_rejected(client: TestClient) -> None:
    assert _register(client).status_code == 201

    response = _register(client, email="PERSON@example.com")

    assert response.status_code == 409


def test_public_registration_cannot_create_admin(client: TestClient) -> None:
    payload = {
        "full_name": "Example Admin",
        "email": "admin@example.com",
        "password": "secure-password-123",
        "role": "admin",
    }

    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 422


def test_login_succeeds_and_returns_bearer_token(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "secure-password-123"},
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] > 0
    assert response.json()["user"]["role"] == "public"


def test_incorrect_password_is_rejected(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "incorrect-password"},
    )

    assert response.status_code == 401


def test_invalid_email_is_rejected(client: TestClient) -> None:
    response = _register(client, email="not-an-email")

    assert response.status_code == 422


def test_me_returns_current_user_for_valid_token(client: TestClient) -> None:
    _register(client)
    login_response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "secure-password-123"},
    )
    token = login_response.json()["access_token"]

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "person@example.com"


def test_me_rejects_missing_token(client: TestClient) -> None:
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_rejects_invalid_token(client: TestClient) -> None:
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.token.value"},
    )

    assert response.status_code == 401


def test_inactive_account_cannot_log_in(client: TestClient, test_engine: Engine) -> None:
    _register(client)
    with Session(test_engine) as db:
        user = db.scalar(select(User).where(User.email == "person@example.com"))
        assert user is not None
        user.is_active = False
        db.commit()

    response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "secure-password-123"},
    )

    assert response.status_code == 401


def test_inactive_account_cannot_use_existing_token(
    client: TestClient,
    test_engine: Engine,
) -> None:
    _register(client)
    login_response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "secure-password-123"},
    )
    token = login_response.json()["access_token"]
    with Session(test_engine) as db:
        user = db.scalar(select(User).where(User.email == "person@example.com"))
        assert user is not None
        user.is_active = False
        db.commit()

    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_password_hash_is_never_returned(client: TestClient) -> None:
    registered = _register(client)
    login_response = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "secure-password-123"},
    )
    token = login_response.json()["access_token"]
    profile = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert "hashed_password" not in registered.json()
    assert "hashed_password" not in login_response.json()["user"]
    assert "hashed_password" not in profile.json()


def test_initial_admin_creation_refuses_duplicate_admin(
    client: TestClient,
    test_engine: Engine,
) -> None:
    admin_request = AdminCreateRequest(
        full_name="Initial Admin",
        email="admin@example.com",
        password="secure-admin-password",
    )
    with Session(test_engine) as db:
        created = create_initial_admin(db, admin_request)
        assert created.role == UserRole.ADMIN.value
        try:
            create_initial_admin(db, admin_request)
        except ValueError as exc:
            assert "already exists" in str(exc)
        else:
            raise AssertionError("A second admin account should be refused.")


def test_non_admin_is_denied_by_admin_role_dependency() -> None:
    protected_app = FastAPI()

    @protected_app.get("/admin-only")
    def admin_only(
        current_user: User = Depends(require_roles(UserRole.ADMIN)),
    ) -> dict[str, str]:
        return {"role": current_user.role}

    protected_app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        role=UserRole.PUBLIC.value
    )

    response = TestClient(protected_app).get("/admin-only")

    assert response.status_code == 403


def test_models_include_expected_tables(test_engine: Engine) -> None:
    assert set(Organization.metadata.tables) == {
        "donations",
        "organizations",
        "users",
        "ngo_donation_matches",
        "delivery_tasks",
        "delivery_task_declines",
    }

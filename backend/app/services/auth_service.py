"""User registration and credential authentication services."""

from fastapi import HTTPException, status
import json
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.enums import UserRole
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.auth import AdminCreateRequest, RegisterRequest
from backend.app.utils.security import hash_password, verify_password


def _create_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    phone: str | None,
    role: UserRole,
    organization_data: dict[str, object] | None = None,
) -> User:
    organization = (
        Organization(**organization_data) if organization_data is not None else None
    )
    user = User(
        full_name=full_name.strip(),
        email=email,
        hashed_password=hash_password(password),
        phone=phone,
        role=role.value,
        organization=organization,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("An account with this email already exists.") from exc
    db.refresh(user)
    return user


def register_user(db: Session, request: RegisterRequest) -> User:
    """Register a non-admin user and its optional organization atomically."""
    existing = db.scalar(select(User.id).where(User.email == request.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    organization_data = None
    if request.organization is not None:
        organization_data = request.organization.model_dump()
        organization_data["organization_type"] = request.organization.organization_type.value
        if organization_data.get("required_categories") is not None:
            organization_data["required_categories"] = json.dumps(
                organization_data["required_categories"]
            )

    try:
        return _create_user(
            db,
            full_name=request.full_name,
            email=request.email,
            password=request.password,
            phone=request.phone,
            role=UserRole(request.role.value),
            organization_data=organization_data,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc


def create_initial_admin(db: Session, request: AdminCreateRequest) -> User:
    """Create the first administrator; refuse additional admin accounts."""
    existing_admin = db.scalar(
        select(User.id).where(User.role == UserRole.ADMIN.value).limit(1)
    )
    if existing_admin is not None:
        raise ValueError("An admin account already exists; refusing to create another.")

    existing_email = db.scalar(select(User.id).where(User.email == request.email))
    if existing_email is not None:
        raise ValueError("An account with this email already exists.")

    return _create_user(
        db,
        full_name=request.full_name,
        email=request.email,
        password=request.password,
        phone=request.phone,
        role=UserRole.ADMIN,
    )


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return an active user only when the supplied password is valid."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user

"""Authentication request and response schemas."""

import re
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.models.enums import OrganizationType, RegistrationRole
from backend.app.schemas.user import UserRead


class OrganizationRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    organization_type: OrganizationType
    description: str = Field(min_length=1, max_length=2000)
    address: str = Field(min_length=1, max_length=500)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    pincode: str = Field(min_length=1, max_length=20)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    contact_number: str = Field(min_length=1, max_length=32)
    required_categories: list[str] | None = None
    demand_quantity: float | None = Field(default=None, gt=0)
    demand_unit: str | None = Field(default=None, max_length=20)
    preferred_pickup_radius_km: float | None = Field(default=None, gt=0)
    is_available: bool = True

    @field_validator(
        "name",
        "description",
        "address",
        "city",
        "state",
        "pincode",
        "contact_number",
    )
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank.")
        return normalized


class EmailPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required.")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_bcrypt_password_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be no more than 72 UTF-8 bytes.")
        return value


class RegisterRequest(EmailPasswordRequest):
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=32)
    role: RegistrationRole
    organization: OrganizationRegistration | None = None

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name must not be blank.")
        return normalized

    @field_validator("password")
    @classmethod
    def require_registration_password_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        return value

    @model_validator(mode="after")
    def validate_organization(self) -> Self:
        if self.role in (RegistrationRole.RESTAURANT, RegistrationRole.NGO):
            if self.organization is None:
                raise ValueError("Organization details are required for this role.")
            if self.organization.organization_type.value != self.role.value:
                raise ValueError("Organization type must match the selected role.")
        elif self.organization is not None:
            raise ValueError("Only restaurant and NGO registrations accept organization details.")
        return self


class LoginRequest(EmailPasswordRequest):
    pass


class AdminCreateRequest(EmailPasswordRequest):
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=32)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name must not be blank.")
        return normalized

    @field_validator("password")
    @classmethod
    def require_admin_password_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must contain at least 8 characters.")
        return value


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserRead

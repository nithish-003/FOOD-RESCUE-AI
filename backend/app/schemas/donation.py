"""Donation request and response schemas."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

from backend.app.models.enums import DonationStatus, FoodCategory, QuantityUnit


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class DonationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=3000)
    category: FoodCategory
    quantity: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    unit: QuantityUnit
    preparation_time: datetime
    pickup_deadline: datetime
    handling_instructions: str = Field(min_length=1, max_length=2000)
    pickup_address: str = Field(min_length=1, max_length=500)
    image_path: str | None = Field(default=None, max_length=128)

    @field_validator(
        "food_name",
        "description",
        "handling_instructions",
        "pickup_address",
    )
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank.")
        return normalized

    @field_validator("preparation_time", "pickup_deadline")
    @classmethod
    def normalize_dates(cls, value: datetime) -> datetime:
        return _as_utc(value)

    @model_validator(mode="after")
    def validate_pickup_deadline(self) -> Self:
        if self.pickup_deadline <= self.preparation_time:
            raise ValueError("Pickup deadline must be after preparation time.")
        return self


class DonationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, min_length=1, max_length=3000)
    category: FoodCategory | None = None
    quantity: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    unit: QuantityUnit | None = None
    preparation_time: datetime | None = None
    pickup_deadline: datetime | None = None
    handling_instructions: str | None = Field(
        default=None, min_length=1, max_length=2000
    )
    pickup_address: str | None = Field(default=None, min_length=1, max_length=500)
    image_path: str | None = Field(default=None, max_length=128)

    @field_validator(
        "food_name",
        "description",
        "handling_instructions",
        "pickup_address",
    )
    @classmethod
    def normalize_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        normalized = value.strip()
        if not normalized:
            raise ValueError("This field must not be blank.")
        return normalized

    @field_validator("preparation_time", "pickup_deadline")
    @classmethod
    def normalize_dates(cls, value: datetime | None) -> datetime | None:
        return _as_utc(value) if value is not None else None

    @field_validator("image_path")
    @classmethod
    def validate_image_path(cls, value: str | None) -> str | None:
        if value == "":
            raise ValueError("Image path must be a server-generated image name.")
        return value

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> Self:
        nullable_fields = {"image_path"}
        for field_name in self.model_fields_set - nullable_fields:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        if (
            self.preparation_time is not None
            and self.pickup_deadline is not None
            and self.pickup_deadline <= self.preparation_time
        ):
            raise ValueError("Pickup deadline must be after preparation time.")
        return self


class DonationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
    restaurant_user_id: int
    organization_id: int
    food_name: str
    description: str
    category: FoodCategory
    quantity: Decimal
    unit: QuantityUnit
    preparation_time: datetime
    pickup_deadline: datetime
    handling_instructions: str
    pickup_address: str
    image_path: str | None
    status: DonationStatus
    accepted_ngo_organization_id: int | None = None
    accepted_ngo_name: str | None = None
    delivery_task_status: str | None = None
    volunteer_user_id: int | None = None
    volunteer_name: str | None = None
    assigned_at: datetime | None = None
    picked_up_at: datetime | None = None
    delivered_at: datetime | None = None
    confirmed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("preparation_time", "pickup_deadline", mode="after")
    @classmethod
    def normalize_response_dates(cls, value: datetime) -> datetime:
        return _as_utc(value)

    @computed_field(return_type=str | None)
    @property
    def image_url(self) -> str | None:
        if self.image_path is None:
            return None
        return f"/api/donations/images/{self.image_path}"



class DonationOverviewRead(BaseModel):
    restaurant_name: str
    address: str
    city: str
    state: str
    pincode: str
    contact_number: str
    total_donations: int
    available_donations: int
    picked_up_donations: int
    delivered_donations: int


class UploadedImageRead(BaseModel):
    image_path: str
    image_url: str

"""Volunteer delivery task schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models.enums import DeliveryTaskStatus, FoodCategory, QuantityUnit


class DeliveryStatusUpdate(BaseModel):
    status: DeliveryTaskStatus
    confirmation: str | None = Field(default=None, max_length=2000)


class DeliveryConfirmation(BaseModel):
    confirmation: str | None = Field(default=None, max_length=2000)


class VolunteerTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donation_id: int
    status: DeliveryTaskStatus
    pickup_confirmation: str | None
    delivery_confirmation: str | None
    ngo_confirmation: str | None
    created_at: datetime
    assigned_at: datetime | None
    picked_up_at: datetime | None
    delivered_at: datetime | None
    confirmed_at: datetime | None
    cancelled_at: datetime | None
    updated_at: datetime

    food_name: str
    description: str
    category: FoodCategory
    quantity: Decimal
    unit: QuantityUnit
    pickup_deadline: datetime
    pickup_address: str
    restaurant_name: str
    restaurant_address: str
    restaurant_contact: str
    ngo_name: str
    ngo_address: str
    ngo_contact: str
    volunteer_name: str | None = None


class VolunteerProfileRead(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str | None
    is_active: bool


class VolunteerOverviewRead(BaseModel):
    available_tasks: int
    assigned_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    volunteer_name: str

"""Public-safe and impact response schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.models.enums import FoodCategory, QuantityUnit


class PublicDonationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
    food_name: str
    description: str
    category: FoodCategory
    quantity: Decimal
    unit: QuantityUnit
    pickup_deadline: datetime
    created_at: datetime


class PublicNgoRead(BaseModel):
    id: int
    name: str
    description: str
    city: str
    state: str
    is_verified: bool
    is_available: bool
    preferred_pickup_radius_km: float | None = None


class PublicDonationPage(BaseModel):
    items: list[PublicDonationRead]
    total: int
    page: int
    page_size: int
    pages: int


class PublicNgoPage(BaseModel):
    items: list[PublicNgoRead]
    total: int
    page: int
    page_size: int
    pages: int


class ImpactRead(BaseModel):
    food_rescued_quantity: Decimal
    completed_donations: int
    ngos_helped: int
    active_volunteers: int
    estimated_meals_served: int
    meals_estimate_formula: str

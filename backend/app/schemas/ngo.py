"""NGO dashboard request and response schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from backend.app.models.enums import DonationStatus, FoodCategory, QuantityUnit


class NgoMatchExplanation(BaseModel):
    score: int
    explanations: list[str]


class NgoDonationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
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
    created_at: datetime
    accepted_ngo_organization_id: int | None = None
    accepted_ngo_name: str | None = None
    match_score: int | None = None
    match_explanations: list[str] = []
    delivery_task_status: str | None = None
    volunteer_user_id: int | None = None
    volunteer_name: str | None = None

    @property
    def image_url(self) -> str | None:
        return f"/api/donations/images/{self.image_path}" if self.image_path else None


class NgoProfileRead(BaseModel):
    organization_id: int
    organization_name: str
    organization_type: str
    description: str
    address: str
    city: str
    state: str
    pincode: str
    latitude: float | None
    longitude: float | None
    contact_number: str
    is_verified: bool
    required_categories: list[str]
    demand_quantity: float | None
    demand_unit: str | None
    preferred_pickup_radius_km: float | None
    is_available: bool


class NgoOverviewRead(BaseModel):
    ngo_name: str
    available_donations: int
    matched_donations: int
    accepted_donations: int
    delivered_donations: int
    active_donations: int

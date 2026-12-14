"""Admin analytics and moderation schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from backend.app.models.enums import DonationStatus


class UserAdminRead(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    is_verified: bool
    organization_id: int | None
    created_at: datetime


class UserAdminPage(BaseModel):
    items: list[UserAdminRead]
    total: int
    page: int
    page_size: int
    pages: int


class UserActivationUpdate(BaseModel):
    is_active: bool
    is_verified: bool | None = None


class OrganizationModerationUpdate(BaseModel):
    is_verified: bool
    is_available: bool | None = None


class DonationModerationUpdate(BaseModel):
    status: DonationStatus


class AdminOverviewRead(BaseModel):
    total_users: int
    role_counts: dict[str, int]
    total_donations: int
    donation_status_counts: dict[str, int]
    ngo_count: int
    volunteer_count: int
    active_ngos: int
    active_volunteers: int
    completed_donations: int
    confirmed_deliveries: int


class AdminActivityRead(BaseModel):
    id: str
    activity_type: str
    description: str
    created_at: datetime


class AdminReportRead(BaseModel):
    period_days: int
    donations_created: int
    donations_confirmed: int
    users_registered: int
    new_ngos: int
    new_volunteers: int

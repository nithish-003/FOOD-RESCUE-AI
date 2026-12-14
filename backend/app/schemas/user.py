"""Safe user response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from backend.app.models.enums import UserRole


class UserRead(BaseModel):
    """Public user fields; password hashes are intentionally excluded."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str | None
    role: UserRole
    is_active: bool
    organization_id: int | None
    created_at: datetime
    updated_at: datetime

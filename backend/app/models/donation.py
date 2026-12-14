"""Food donation database model."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import (
    DateTime,
    Enum as SqlEnum,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base
from backend.app.models.enums import DonationStatus, FoodCategory, QuantityUnit
from backend.app.models.organization import Organization
from backend.app.models.user import User


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _enum_values(enum_class: type) -> list[str]:
    return [member.value for member in enum_class]


class Donation(Base):
    __tablename__ = "donations"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_donations_positive_quantity"),
        CheckConstraint(
            "pickup_deadline > preparation_time",
            name="ck_donations_pickup_after_preparation",
        ),
        Index(
            "ix_donations_restaurant_created",
            "restaurant_user_id",
            "created_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(
        String(35),
        nullable=False,
        unique=True,
        default=lambda: f"FR-{uuid4().hex.upper()}",
    )
    restaurant_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )
    accepted_ngo_organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=True,
        index=True,
    )
    food_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[FoodCategory] = mapped_column(
        SqlEnum(
            FoodCategory,
            name="donation_food_category",
            native_enum=False,
            create_constraint=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    unit: Mapped[QuantityUnit] = mapped_column(
        SqlEnum(
            QuantityUnit,
            name="donation_quantity_unit",
            native_enum=False,
            create_constraint=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    preparation_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    pickup_deadline: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    handling_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    pickup_address: Mapped[str] = mapped_column(String(500), nullable=False)
    image_path: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[DonationStatus] = mapped_column(
        SqlEnum(
            DonationStatus,
            name="donation_status",
            native_enum=False,
            create_constraint=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        default=DonationStatus.AVAILABLE,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    restaurant_owner: Mapped[User] = relationship(back_populates="donations")
    organization: Mapped[Organization] = relationship(
        back_populates="donations",
        foreign_keys=[organization_id],
    )
    accepted_ngo_organization: Mapped[Organization | None] = relationship(
        foreign_keys=[accepted_ngo_organization_id]
    )
    delivery_task = relationship(
        "DeliveryTask",
        uselist=False,
        foreign_keys="DeliveryTask.donation_id",
    )

    @property
    def accepted_ngo_name(self) -> str | None:
        return (
            self.accepted_ngo_organization.name
            if self.accepted_ngo_organization is not None
            else None
        )

    @property
    def delivery_task_status(self) -> str | None:
        task = getattr(self, "delivery_task", None)
        return task.status.value if task is not None and hasattr(task.status, "value") else (task.status if task is not None else None)

    @property
    def volunteer_user_id(self) -> int | None:
        task = getattr(self, "delivery_task", None)
        return task.volunteer_user_id if task is not None else None

    @property
    def volunteer_name(self) -> str | None:
        task = getattr(self, "delivery_task", None)
        if task is None or task.volunteer_user_id is None:
            return None
        volunteer = getattr(task, "volunteer", None)
        return volunteer.full_name if volunteer is not None else None

    @property
    def assigned_at(self):
        task = getattr(self, "delivery_task", None)
        return task.assigned_at if task is not None else None

    @property
    def picked_up_at(self):
        task = getattr(self, "delivery_task", None)
        return task.picked_up_at if task is not None else None

    @property
    def delivered_at(self):
        task = getattr(self, "delivery_task", None)
        return task.delivered_at if task is not None else None

    @property
    def confirmed_at(self):
        task = getattr(self, "delivery_task", None)
        return task.confirmed_at if task is not None else None

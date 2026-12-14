"""Volunteer delivery task and decline records."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum as SqlEnum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base
from backend.app.models.enums import DeliveryTaskStatus


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _enum_values(enum_class: type) -> list[str]:
    return [member.value for member in enum_class]


class DeliveryTask(Base):
    __tablename__ = "delivery_tasks"
    __table_args__ = (
        UniqueConstraint("donation_id", name="uq_delivery_task_donation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), nullable=False, unique=True, index=True)
    volunteer_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    status: Mapped[DeliveryTaskStatus] = mapped_column(
        SqlEnum(
            DeliveryTaskStatus,
            name="delivery_task_status",
            native_enum=False,
            create_constraint=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        default=DeliveryTaskStatus.WAITING_FOR_VOLUNTEER,
        index=True,
    )
    pickup_confirmation: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_confirmation: Mapped[str | None] = mapped_column(Text, nullable=True)
    ngo_confirmation: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    picked_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)
    volunteer = relationship("User", foreign_keys=[volunteer_user_id])


class DeliveryTaskDecline(Base):
    __tablename__ = "delivery_task_declines"
    __table_args__ = (
        UniqueConstraint("task_id", "volunteer_user_id", name="uq_delivery_decline"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("delivery_tasks.id"), nullable=False, index=True)
    volunteer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    declined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

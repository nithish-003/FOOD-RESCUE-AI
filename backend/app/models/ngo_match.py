"""Deterministic NGO-to-donation match records."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class NgoMatch(Base):
    __tablename__ = "ngo_donation_matches"
    __table_args__ = (
        UniqueConstraint("donation_id", "ngo_organization_id", name="uq_ngo_donation_match"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    donation_id: Mapped[int] = mapped_column(ForeignKey("donations.id"), nullable=False, index=True)
    ngo_organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="matched", index=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    explanations: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    matched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

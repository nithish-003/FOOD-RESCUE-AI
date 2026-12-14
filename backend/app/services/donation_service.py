"""Donation ownership, validation, and persistence services."""

import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.models.donation import Donation
from backend.app.models.enums import DonationStatus, UserRole
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.donation import (
    DonationCreate,
    DonationOverviewRead,
    DonationUpdate,
)


_CANCELLABLE_STATUSES = {
    DonationStatus.AVAILABLE,
    DonationStatus.MATCHED,
    DonationStatus.ACCEPTED,
    DonationStatus.VOLUNTEER_ASSIGNED,
}


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def get_restaurant_organization(db: Session, user: User) -> Organization:
    if user.role != UserRole.RESTAURANT.value or user.organization_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A restaurant account with a restaurant organization is required.",
        )

    organization = db.get(Organization, user.organization_id)
    if (
        organization is None
        or organization.organization_type != UserRole.RESTAURANT.value
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A valid restaurant organization is required.",
        )
    return organization


def resolve_owned_image_path(
    user: User,
    filename: str,
    *,
    missing_status: int = status.HTTP_422_UNPROCESSABLE_CONTENT,
) -> Path:
    pattern = rf"u{user.id}_[0-9a-f]{{32}}\.(?:jpg|jpeg|png|webp)"
    if re.fullmatch(pattern, filename) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Use an image uploaded for this restaurant account.",
        )

    upload_root = settings.UPLOAD_DIR.resolve()
    image_path = (upload_root / filename).resolve()
    if image_path.parent != upload_root or not image_path.is_file():
        raise HTTPException(
            status_code=missing_status,
            detail="The uploaded food image was not found.",
        )
    return image_path


def create_donation(
    db: Session,
    user: User,
    request: DonationCreate,
) -> Donation:
    organization = get_restaurant_organization(db, user)
    if request.image_path is not None:
        resolve_owned_image_path(user, request.image_path)

    donation = Donation(
        restaurant_user_id=user.id,
        organization_id=organization.id,
        **request.model_dump(),
    )
    db.add(donation)
    db.commit()
    db.refresh(donation)
    return donation


def list_restaurant_donations(db: Session, user: User) -> list[Donation]:
    get_restaurant_organization(db, user)
    statement = (
        select(Donation)
        .where(Donation.restaurant_user_id == user.id)
        .order_by(Donation.created_at.desc(), Donation.id.desc())
    )
    return list(db.scalars(statement).all())


def get_owned_donation(db: Session, user: User, donation_id: int) -> Donation:
    get_restaurant_organization(db, user)
    donation = db.scalar(
        select(Donation).where(
            Donation.id == donation_id,
            Donation.restaurant_user_id == user.id,
        )
    )
    if donation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Donation not found.",
        )
    return donation


def update_donation(
    db: Session,
    user: User,
    donation_id: int,
    request: DonationUpdate,
) -> Donation:
    donation = get_owned_donation(db, user, donation_id)
    if donation.status != DonationStatus.AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only available donations can be edited.",
        )

    changes = request.model_dump(exclude_unset=True)
    if "image_path" in changes and changes["image_path"] is not None:
        resolve_owned_image_path(user, changes["image_path"])

    preparation_time = _as_utc(
        changes.get("preparation_time", donation.preparation_time)
    )
    pickup_deadline = _as_utc(
        changes.get("pickup_deadline", donation.pickup_deadline)
    )
    if pickup_deadline <= preparation_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Pickup deadline must be after preparation time.",
        )

    for field_name, value in changes.items():
        setattr(donation, field_name, value)
    db.commit()
    db.refresh(donation)
    return donation


def cancel_donation(db: Session, user: User, donation_id: int) -> None:
    donation = get_owned_donation(db, user, donation_id)
    if donation.status not in _CANCELLABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This donation can no longer be cancelled after pickup, delivery, "
                "expiry, or previous cancellation."
            ),
        )

    donation.status = DonationStatus.CANCELLED
    from backend.app.models.delivery import DeliveryTask
    from backend.app.models.enums import DeliveryTaskStatus
    task = db.scalar(
        select(DeliveryTask).where(DeliveryTask.donation_id == donation.id)
    )
    if task is not None and task.status not in {
        DeliveryTaskStatus.DELIVERED,
        DeliveryTaskStatus.CONFIRMED,
    }:
        task.status = DeliveryTaskStatus.CANCELLED
        task.cancelled_at = datetime.now(timezone.utc)
    db.commit()


def get_restaurant_overview(db: Session, user: User) -> DonationOverviewRead:
    organization = get_restaurant_organization(db, user)
    counts = db.execute(
        select(
            func.count(Donation.id),
            func.sum(
                case(
                    (Donation.status == DonationStatus.AVAILABLE, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Donation.status == DonationStatus.PICKED_UP, 1),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (Donation.status == DonationStatus.DELIVERED, 1),
                    else_=0,
                )
            ),
        ).where(Donation.restaurant_user_id == user.id)
    ).one()

    return DonationOverviewRead(
        restaurant_name=organization.name,
        address=organization.address,
        city=organization.city,
        state=organization.state,
        pincode=organization.pincode,
        contact_number=organization.contact_number,
        total_donations=counts[0],
        available_donations=counts[1] or 0,
        picked_up_donations=counts[2] or 0,
        delivered_donations=counts[3] or 0,
    )

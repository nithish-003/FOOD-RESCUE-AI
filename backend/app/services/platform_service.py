"""Public discovery, impact analytics, and admin moderation services."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from math import ceil

from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.app.models.delivery import DeliveryTask
from backend.app.models.donation import Donation
from backend.app.models.enums import (
    DeliveryTaskStatus,
    DonationStatus,
    FoodCategory,
    QuantityUnit,
    UserRole,
)
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.admin import (
    AdminActivityRead,
    AdminOverviewRead,
    AdminReportRead,
    UserAdminPage,
    UserAdminRead,
)
from backend.app.schemas.public import (
    ImpactRead,
    PublicDonationPage,
    PublicDonationRead,
    PublicNgoPage,
    PublicNgoRead,
)


MEALS_FORMULA = (
    "Estimated meals = kg x 4 + g / 200 + servings + portions + "
    "boxes x 10 + trays x 10 + packages x 4 + liters x 4. "
    "Only NGO-confirmed donations are included."
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def require_admin(user: User) -> None:
    if user.role != UserRole.ADMIN.value:
        raise HTTPException(403, "Administrator access required.")


def list_public_donations(
    db: Session,
    *,
    category: FoodCategory | None,
    location: str | None,
    page: int,
    page_size: int,
) -> PublicDonationPage:
    now = _utc_now()
    statement = select(Donation).where(
        Donation.status == DonationStatus.AVAILABLE,
        Donation.pickup_deadline > now,
    )
    if category is not None:
        statement = statement.where(Donation.category == category)
    if location:
        needle = f"%{location.strip()}%"
        statement = statement.where(
            Donation.pickup_address.ilike(needle)
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    pages = max(1, ceil(total / page_size))
    statement = statement.order_by(
        Donation.pickup_deadline.asc(),
        Donation.created_at.desc(),
    ).offset((page - 1) * page_size).limit(page_size)
    items = [
        PublicDonationRead.model_validate(item)
        for item in db.scalars(statement).all()
    ]
    return PublicDonationPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def get_public_donation(db: Session, donation_id: int) -> PublicDonationRead:
    donation = db.get(Donation, donation_id)
    if (
        donation is None
        or donation.status != DonationStatus.AVAILABLE
        or _as_utc(donation.pickup_deadline) <= _utc_now()
    ):
        raise HTTPException(404, "Available donation not found.")
    return PublicDonationRead.model_validate(donation)


def list_public_ngos(
    db: Session,
    *,
    location: str | None,
    page: int,
    page_size: int,
) -> PublicNgoPage:
    statement = select(Organization).where(
        Organization.organization_type == "ngo"
    )
    if location:
        needle = f"%{location.strip()}%"
        statement = statement.where(
            (Organization.city.ilike(needle))
            | (Organization.state.ilike(needle))
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    pages = max(1, ceil(total / page_size))
    statement = statement.order_by(
        Organization.is_verified.desc(),
        Organization.name.asc(),
    ).offset((page - 1) * page_size).limit(page_size)
    items = [
        PublicNgoRead(
            id=item.id,
            name=item.name,
            description=item.description,
            city=item.city,
            state=item.state,
            is_verified=item.is_verified,
            is_available=item.is_available,
            preferred_pickup_radius_km=item.preferred_pickup_radius_km,
        )
        for item in db.scalars(statement).all()
    ]
    return PublicNgoPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def get_public_ngo(db: Session, ngo_id: int) -> PublicNgoRead:
    ngo = db.get(Organization, ngo_id)
    if ngo is None or ngo.organization_type != "ngo":
        raise HTTPException(404, "NGO not found.")
    return PublicNgoRead(
        id=ngo.id,
        name=ngo.name,
        description=ngo.description,
        city=ngo.city,
        state=ngo.state,
        is_verified=ngo.is_verified,
        is_available=ngo.is_available,
        preferred_pickup_radius_km=ngo.preferred_pickup_radius_km,
    )


def _confirmed_donations(db: Session) -> list[Donation]:
    return list(db.scalars(
        select(Donation)
        .join(DeliveryTask, DeliveryTask.donation_id == Donation.id)
        .where(
            DeliveryTask.status == DeliveryTaskStatus.CONFIRMED,
            Donation.status.in_([
                DonationStatus.DELIVERED,
            ]),
        )
    ).all())


def get_impact(db: Session) -> ImpactRead:
    confirmed = _confirmed_donations(db)
    total_quantity = sum(
        (item.quantity for item in confirmed),
        Decimal("0"),
    )

    meals = 0
    for item in confirmed:
        quantity = float(item.quantity)
        unit = item.unit.value if hasattr(item.unit, "value") else str(item.unit)
        if unit == QuantityUnit.KG.value:
            meals += quantity * 4
        elif unit == QuantityUnit.G.value:
            meals += quantity / 200
        elif unit in {
            QuantityUnit.SERVINGS.value,
            QuantityUnit.PORTIONS.value,
        }:
            meals += quantity
        elif unit in {
            QuantityUnit.BOXES.value,
            QuantityUnit.TRAYS.value,
        }:
            meals += quantity * 10
        elif unit in {
            QuantityUnit.PACKAGES.value,
            QuantityUnit.LITERS.value,
        }:
            meals += quantity * 4

    ngo_ids = {
        item.accepted_ngo_organization_id
        for item in confirmed
        if item.accepted_ngo_organization_id is not None
    }
    active_volunteers = db.scalar(
        select(func.count(func.distinct(DeliveryTask.volunteer_user_id))).where(
            DeliveryTask.status.in_([
                DeliveryTaskStatus.ASSIGNED,
                DeliveryTaskStatus.PICKED_UP,
                DeliveryTaskStatus.DELIVERED,
            ]),
            DeliveryTask.volunteer_user_id.is_not(None),
        )
    ) or 0
    return ImpactRead(
        food_rescued_quantity=total_quantity,
        completed_donations=len(confirmed),
        ngos_helped=len(ngo_ids),
        active_volunteers=active_volunteers,
        estimated_meals_served=max(0, int(meals)),
        meals_estimate_formula=MEALS_FORMULA,
    )


def get_admin_overview(db: Session, user: User) -> AdminOverviewRead:
    require_admin(user)
    role_counts = {
        role.value: db.scalar(
            select(func.count(User.id)).where(User.role == role.value)
        ) or 0
        for role in UserRole
    }
    status_counts = {
        status.value: db.scalar(
            select(func.count(Donation.id)).where(Donation.status == status)
        ) or 0
        for status in DonationStatus
    }
    return AdminOverviewRead(
        total_users=db.scalar(select(func.count(User.id))) or 0,
        role_counts=role_counts,
        total_donations=db.scalar(select(func.count(Donation.id))) or 0,
        donation_status_counts=status_counts,
        ngo_count=db.scalar(select(func.count(User.id)).where(
            User.role == UserRole.NGO.value
        )) or 0,
        volunteer_count=db.scalar(select(func.count(User.id)).where(
            User.role == UserRole.VOLUNTEER.value
        )) or 0,
        active_ngos=db.scalar(select(func.count(Organization.id)).where(
            Organization.organization_type == "ngo",
            Organization.is_available == True,
        )) or 0,
        active_volunteers=db.scalar(select(func.count(func.distinct(DeliveryTask.volunteer_user_id))).where(
            DeliveryTask.status.in_([
                DeliveryTaskStatus.ASSIGNED,
                DeliveryTaskStatus.PICKED_UP,
                DeliveryTaskStatus.DELIVERED,
            ]),
        )) or 0,
        completed_donations=status_counts[DonationStatus.DELIVERED.value],
        confirmed_deliveries=db.scalar(select(func.count(DeliveryTask.id)).where(
            DeliveryTask.status == DeliveryTaskStatus.CONFIRMED
        )) or 0,
    )


def list_admin_users(
    db: Session,
    user: User,
    *,
    role: str | None,
    search: str | None,
    page: int,
    page_size: int,
) -> UserAdminPage:
    require_admin(user)
    statement = select(User)
    if role:
        if role not in {item.value for item in UserRole}:
            raise HTTPException(422, "Invalid role filter.")
        statement = statement.where(User.role == role)
    if search:
        needle = f"%{search.strip()}%"
        statement = statement.where(
            (User.full_name.ilike(needle)) | (User.email.ilike(needle))
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    pages = max(1, ceil(total / page_size))
    statement = statement.order_by(User.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size)
    items = [
        UserAdminRead(
            id=item.id,
            full_name=item.full_name,
            email=item.email,
            role=item.role,
            is_active=item.is_active,
            is_verified=getattr(item, "is_verified", False),
            organization_id=item.organization_id,
            created_at=item.created_at,
        )
        for item in db.scalars(statement).all()
    ]
    return UserAdminPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def set_user_active(
    db: Session,
    admin: User,
    user_id: int,
    is_active: bool,
    is_verified: bool | None = None,
) -> UserAdminRead:
    require_admin(admin)
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found.")
    if target.role == UserRole.ADMIN.value and not is_active:
        raise HTTPException(409, "An administrator account cannot be deactivated.")
    target.is_active = is_active
    if is_verified is not None:
        target.is_verified = is_verified
    db.commit()
    db.refresh(target)
    return UserAdminRead(
        id=target.id,
        full_name=target.full_name,
        email=target.email,
        role=target.role,
        is_active=target.is_active,
        is_verified=target.is_verified,
        organization_id=target.organization_id,
        created_at=target.created_at,
    )


def moderate_donation(
    db: Session,
    admin: User,
    donation_id: int,
    status_value: DonationStatus,
) -> dict:
    require_admin(admin)
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found.")
    if status_value not in {DonationStatus.CANCELLED, DonationStatus.EXPIRED}:
        raise HTTPException(422, "Moderation can only cancel or expire a donation.")
    donation.status = status_value
    task = db.scalar(select(DeliveryTask).where(DeliveryTask.donation_id == donation_id))
    if task is not None and status_value == DonationStatus.CANCELLED:
        task.status = DeliveryTaskStatus.CANCELLED
        task.cancelled_at = _utc_now()
    db.commit()
    return {"id": donation.id, "status": donation.status.value}


def moderate_organization(
    db: Session,
    admin: User,
    organization_id: int,
    *,
    is_verified: bool,
    is_available: bool | None,
) -> dict:
    require_admin(admin)
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(404, "Organization not found.")
    organization.is_verified = is_verified
    if is_available is not None:
        organization.is_available = is_available
    db.commit()
    return {
        "id": organization.id,
        "name": organization.name,
        "organization_type": organization.organization_type,
        "is_verified": organization.is_verified,
        "is_available": organization.is_available,
    }


def list_admin_donations(
    db: Session,
    admin: User,
    *,
    status_value: DonationStatus | None,
    search: str | None,
    page: int,
    page_size: int,
) -> dict:
    require_admin(admin)
    statement = select(Donation)
    if status_value:
        statement = statement.where(Donation.status == status_value)
    if search:
        needle = f"%{search.strip()}%"
        statement = statement.where(
            (Donation.food_name.ilike(needle))
            | (Donation.reference.ilike(needle))
        )
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    pages = max(1, ceil(total / page_size))
    statement = statement.order_by(Donation.created_at.desc()).offset(
        (page - 1) * page_size
    ).limit(page_size)
    items = []
    for donation in db.scalars(statement).all():
        items.append({
            "id": donation.id,
            "reference": donation.reference,
            "food_name": donation.food_name,
            "category": donation.category.value,
            "quantity": str(donation.quantity),
            "unit": donation.unit.value,
            "status": donation.status.value,
            "pickup_deadline": donation.pickup_deadline.isoformat(),
            "created_at": donation.created_at.isoformat(),
        })
    return {"items": items, "total": total, "page": page, "page_size": page_size, "pages": pages}


def get_admin_activity(db: Session, admin: User, limit: int) -> list[AdminActivityRead]:
    require_admin(admin)
    activity: list[AdminActivityRead] = []
    for donation in db.scalars(
        select(Donation).order_by(Donation.updated_at.desc()).limit(limit)
    ).all():
        activity.append(AdminActivityRead(
            id=f"donation-{donation.id}",
            activity_type="donation",
            description=f"{donation.reference}: {donation.food_name} is {donation.status.value}",
            created_at=donation.updated_at,
        ))
    for user in db.scalars(
        select(User).order_by(User.created_at.desc()).limit(limit)
    ).all():
        activity.append(AdminActivityRead(
            id=f"user-{user.id}",
            activity_type="user",
            description=f"{user.full_name} joined as {user.role}",
            created_at=user.created_at,
        ))
    activity.sort(key=lambda item: item.created_at, reverse=True)
    return activity[:limit]


def get_admin_report(db: Session, admin: User, period_days: int) -> AdminReportRead:
    require_admin(admin)
    start = _utc_now() - timedelta(days=period_days)
    donations_created = db.scalar(select(func.count(Donation.id)).where(
        Donation.created_at >= start
    )) or 0
    confirmed = db.scalar(select(func.count(DeliveryTask.id)).where(
        DeliveryTask.status == DeliveryTaskStatus.CONFIRMED,
        DeliveryTask.confirmed_at >= start,
    )) or 0
    users_registered = db.scalar(select(func.count(User.id)).where(
        User.created_at >= start
    )) or 0
    ngos = db.scalar(select(func.count(User.id)).where(
        User.role == UserRole.NGO.value,
        User.created_at >= start,
    )) or 0
    volunteers = db.scalar(select(func.count(User.id)).where(
        User.role == UserRole.VOLUNTEER.value,
        User.created_at >= start,
    )) or 0
    return AdminReportRead(
        period_days=period_days,
        donations_created=donations_created,
        donations_confirmed=confirmed,
        users_registered=users_registered,
        new_ngos=ngos,
        new_volunteers=volunteers,
    )

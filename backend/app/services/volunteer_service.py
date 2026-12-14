"""Volunteer delivery task operations and status transitions."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.app.models.delivery import DeliveryTask, DeliveryTaskDecline
from backend.app.models.donation import Donation
from backend.app.models.enums import DeliveryTaskStatus, DonationStatus, UserRole
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.volunteer import (
    VolunteerOverviewRead,
    VolunteerProfileRead,
    VolunteerTaskRead,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_volunteer(db: Session, user: User) -> User:
    if user.role != UserRole.VOLUNTEER.value:
        raise HTTPException(403, "A volunteer account is required.")
    return user


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _task_read(db: Session, task: DeliveryTask) -> VolunteerTaskRead:
    donation = db.get(Donation, task.donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found.")
    restaurant = db.get(Organization, donation.organization_id)
    ngo = db.get(Organization, donation.accepted_ngo_organization_id) if donation.accepted_ngo_organization_id else None
    volunteer = db.get(User, task.volunteer_user_id) if task.volunteer_user_id else None
    return VolunteerTaskRead(
        id=task.id,
        donation_id=task.donation_id,
        status=task.status,
        pickup_confirmation=task.pickup_confirmation,
        delivery_confirmation=task.delivery_confirmation,
        ngo_confirmation=task.ngo_confirmation,
        created_at=task.created_at,
        assigned_at=task.assigned_at,
        picked_up_at=task.picked_up_at,
        delivered_at=task.delivered_at,
        confirmed_at=task.confirmed_at,
        cancelled_at=task.cancelled_at,
        updated_at=task.updated_at,
        food_name=donation.food_name,
        description=donation.description,
        category=donation.category,
        quantity=donation.quantity,
        unit=donation.unit,
        pickup_deadline=donation.pickup_deadline,
        pickup_address=donation.pickup_address,
        restaurant_name=restaurant.name if restaurant else "",
        restaurant_address=(
            f"{restaurant.address}, {restaurant.city}, {restaurant.state} {restaurant.pincode}"
            if restaurant else ""
        ),
        restaurant_contact=restaurant.contact_number if restaurant else "",
        ngo_name=ngo.name if ngo else "",
        ngo_address=(
            f"{ngo.address}, {ngo.city}, {ngo.state} {ngo.pincode}"
            if ngo else ""
        ),
        ngo_contact=ngo.contact_number if ngo else "",
        volunteer_name=volunteer.full_name if volunteer else None,
    )


def expire_tasks(db: Session) -> None:
    now = _utc_now()
    tasks = list(db.scalars(
        select(DeliveryTask).join(Donation, DeliveryTask.donation_id == Donation.id).where(
            DeliveryTask.status.in_([
                DeliveryTaskStatus.WAITING_FOR_VOLUNTEER,
                DeliveryTaskStatus.ASSIGNED,
            ]),
            Donation.pickup_deadline <= now,
        )
    ).all())
    for task in tasks:
        task.status = DeliveryTaskStatus.EXPIRED
        task.cancelled_at = now
        donation = db.get(Donation, task.donation_id)
        if donation is not None:
            donation.status = DonationStatus.EXPIRED
    db.commit()


def list_available_tasks(db: Session, user: User) -> list[VolunteerTaskRead]:
    _get_volunteer(db, user)
    expire_tasks(db)
    tasks = list(db.scalars(
        select(DeliveryTask)
        .where(
            DeliveryTask.status == DeliveryTaskStatus.WAITING_FOR_VOLUNTEER,
            DeliveryTask.volunteer_user_id.is_(None),
        )
        .order_by(DeliveryTask.created_at.asc())
    ).all())
    declines = {
        decline.task_id
        for decline in db.scalars(
            select(DeliveryTaskDecline).where(
                DeliveryTaskDecline.volunteer_user_id == user.id
            )
        ).all()
    }
    return [_task_read(db, task) for task in tasks if task.id not in declines]


def list_assigned_tasks(db: Session, user: User) -> list[VolunteerTaskRead]:
    _get_volunteer(db, user)
    expire_tasks(db)
    tasks = list(db.scalars(
        select(DeliveryTask).where(
            DeliveryTask.volunteer_user_id == user.id,
            DeliveryTask.status.in_([
                DeliveryTaskStatus.ASSIGNED,
                DeliveryTaskStatus.PICKED_UP,
                DeliveryTaskStatus.DELIVERED,
            ]),
        ).order_by(DeliveryTask.assigned_at.asc())
    ).all())
    return [_task_read(db, task) for task in tasks]


def list_completed_tasks(db: Session, user: User) -> list[VolunteerTaskRead]:
    _get_volunteer(db, user)
    tasks = list(db.scalars(
        select(DeliveryTask).where(
            DeliveryTask.volunteer_user_id == user.id,
            DeliveryTask.status.in_([
                DeliveryTaskStatus.DELIVERED,
                DeliveryTaskStatus.CONFIRMED,
            ]),
        ).order_by(DeliveryTask.delivered_at.desc())
    ).all())
    return [_task_read(db, task) for task in tasks]


def get_task(db: Session, user: User, task_id: int) -> VolunteerTaskRead:
    _get_volunteer(db, user)
    expire_tasks(db)
    task = db.get(DeliveryTask, task_id)
    if task is None:
        raise HTTPException(404, "Delivery task not found.")
    if task.status == DeliveryTaskStatus.WAITING_FOR_VOLUNTEER:
        decline = db.scalar(
            select(DeliveryTaskDecline).where(
                DeliveryTaskDecline.task_id == task.id,
                DeliveryTaskDecline.volunteer_user_id == user.id,
            )
        )
        if decline is not None:
            raise HTTPException(404, "Delivery task not found.")
    elif task.volunteer_user_id != user.id:
        raise HTTPException(404, "Delivery task not found.")
    return _task_read(db, task)


def accept_task(db: Session, user: User, task_id: int) -> VolunteerTaskRead:
    _get_volunteer(db, user)
    expire_tasks(db)
    task = db.get(DeliveryTask, task_id)
    if task is None:
        raise HTTPException(404, "Delivery task not found.")
    if task.status != DeliveryTaskStatus.WAITING_FOR_VOLUNTEER:
        raise HTTPException(409, "This task is no longer available.")

    decline = db.scalar(
        select(DeliveryTaskDecline).where(
            DeliveryTaskDecline.task_id == task_id,
            DeliveryTaskDecline.volunteer_user_id == user.id,
        )
    )
    if decline is not None:
        raise HTTPException(409, "You previously declined this task.")

    now = _utc_now()
    result = db.execute(
        update(DeliveryTask)
        .where(
            DeliveryTask.id == task_id,
            DeliveryTask.status == DeliveryTaskStatus.WAITING_FOR_VOLUNTEER,
            DeliveryTask.volunteer_user_id.is_(None),
        )
        .values(
            status=DeliveryTaskStatus.ASSIGNED,
            volunteer_user_id=user.id,
            assigned_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "This task was accepted by another volunteer.")

    donation = db.get(Donation, task.donation_id)
    if donation is None:
        db.rollback()
        raise HTTPException(404, "Donation not found.")
    donation.status = DonationStatus.VOLUNTEER_ASSIGNED
    db.commit()
    db.refresh(task)
    return _task_read(db, task)


def decline_task(db: Session, user: User, task_id: int) -> None:
    _get_volunteer(db, user)
    task = db.get(DeliveryTask, task_id)
    if task is None:
        raise HTTPException(404, "Delivery task not found.")
    if task.status != DeliveryTaskStatus.WAITING_FOR_VOLUNTEER:
        raise HTTPException(409, "Only waiting tasks can be declined.")
    if task.volunteer_user_id is not None:
        raise HTTPException(409, "This task has already been assigned.")
    existing = db.scalar(
        select(DeliveryTaskDecline).where(
            DeliveryTaskDecline.task_id == task_id,
            DeliveryTaskDecline.volunteer_user_id == user.id,
        )
    )
    if existing is None:
        db.add(DeliveryTaskDecline(task_id=task_id, volunteer_user_id=user.id))
        db.commit()


def update_task_status(
    db: Session,
    user: User,
    task_id: int,
    status_value: DeliveryTaskStatus,
    confirmation: str | None,
) -> VolunteerTaskRead:
    _get_volunteer(db, user)
    task = db.get(DeliveryTask, task_id)
    if task is None:
        raise HTTPException(404, "Delivery task not found.")
    if task.volunteer_user_id != user.id:
        raise HTTPException(403, "You can only update your own assigned task.")
    if task.status in {
        DeliveryTaskStatus.CANCELLED,
        DeliveryTaskStatus.EXPIRED,
        DeliveryTaskStatus.REJECTED,
        DeliveryTaskStatus.CONFIRMED,
    }:
        raise HTTPException(409, "This task can no longer be updated.")

    now = _utc_now()
    donation = db.get(Donation, task.donation_id)
    if status_value == DeliveryTaskStatus.PICKED_UP:
        if task.status != DeliveryTaskStatus.ASSIGNED:
            raise HTTPException(409, "A task must be assigned before pickup.")
        task.status = DeliveryTaskStatus.PICKED_UP
        task.picked_up_at = now
        task.pickup_confirmation = confirmation
        if donation:
            donation.status = DonationStatus.PICKED_UP
    elif status_value == DeliveryTaskStatus.DELIVERED:
        if task.status != DeliveryTaskStatus.PICKED_UP:
            raise HTTPException(409, "A task must be picked up before delivery.")
        task.status = DeliveryTaskStatus.DELIVERED
        task.delivered_at = now
        task.delivery_confirmation = confirmation
        if donation:
            donation.status = DonationStatus.DELIVERED
    else:
        raise HTTPException(422, "Volunteers can only update pickup or delivery status.")
    db.commit()
    db.refresh(task)
    return _task_read(db, task)


def confirm_delivery(db: Session, ngo_user: User, donation_id: int, confirmation: str | None) -> VolunteerTaskRead:
    if ngo_user.role != UserRole.NGO.value or ngo_user.organization_id is None:
        raise HTTPException(403, "An NGO account is required.")
    donation = db.get(Donation, donation_id)
    if donation is None or donation.accepted_ngo_organization_id != ngo_user.organization_id:
        raise HTTPException(404, "Donation not found.")
    task = db.scalar(select(DeliveryTask).where(DeliveryTask.donation_id == donation_id))
    if task is None:
        raise HTTPException(404, "Delivery task not found.")
    if task.status != DeliveryTaskStatus.DELIVERED:
        raise HTTPException(409, "The volunteer must mark the food delivered first.")
    now = _utc_now()
    task.status = DeliveryTaskStatus.CONFIRMED
    task.confirmed_at = now
    task.ngo_confirmation = confirmation
    db.commit()
    db.refresh(task)
    return _task_read(db, task)


def get_profile(db: Session, user: User) -> VolunteerProfileRead:
    _get_volunteer(db, user)
    return VolunteerProfileRead(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        is_active=user.is_active,
    )


def get_overview(db: Session, user: User) -> VolunteerOverviewRead:
    _get_volunteer(db, user)
    expire_tasks(db)
    available = sum(
        1 for task in list(db.scalars(
            select(DeliveryTask).where(
                DeliveryTask.status == DeliveryTaskStatus.WAITING_FOR_VOLUNTEER
            )
        ).all())
        if db.scalar(select(DeliveryTaskDecline.id).where(
            DeliveryTaskDecline.task_id == task.id,
            DeliveryTaskDecline.volunteer_user_id == user.id,
        )) is None
    )
    assigned = db.scalar(select(func.count(DeliveryTask.id)).where(
        DeliveryTask.volunteer_user_id == user.id,
        DeliveryTask.status.in_([
            DeliveryTaskStatus.ASSIGNED,
            DeliveryTaskStatus.PICKED_UP,
        ]),
    )) or 0
    in_progress = db.scalar(select(func.count(DeliveryTask.id)).where(
        DeliveryTask.volunteer_user_id == user.id,
        DeliveryTask.status.in_([
            DeliveryTaskStatus.PICKED_UP,
            DeliveryTaskStatus.DELIVERED,
        ]),
    )) or 0
    completed = db.scalar(select(func.count(DeliveryTask.id)).where(
        DeliveryTask.volunteer_user_id == user.id,
        DeliveryTask.status == DeliveryTaskStatus.CONFIRMED,
    )) or 0
    return VolunteerOverviewRead(
        available_tasks=available,
        assigned_tasks=assigned,
        in_progress_tasks=in_progress,
        completed_tasks=completed,
        volunteer_name=user.full_name,
    )

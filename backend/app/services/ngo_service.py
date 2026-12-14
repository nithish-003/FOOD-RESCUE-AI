"""NGO matching, ownership, and acceptance services."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt

from fastapi import HTTPException, status
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from backend.app.models.donation import Donation
from backend.app.models.enums import DonationStatus, UserRole
from backend.app.models.ngo_match import NgoMatch
from backend.app.models.organization import Organization
from backend.app.models.user import User
from backend.app.schemas.ngo import NgoDonationRead, NgoOverviewRead, NgoProfileRead


_AVAILABLE_STATUSES = {DonationStatus.AVAILABLE, DonationStatus.MATCHED}
_MATCHABLE_UNITS = {"kg", "g", "servings", "portions", "boxes", "trays", "packages", "liters"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def get_ngo_organization(db: Session, user: User) -> Organization:
    if user.role != UserRole.NGO.value or user.organization_id is None:
        raise HTTPException(status_code=403, detail="A valid NGO account is required.")
    organization = db.get(Organization, user.organization_id)
    if organization is None or organization.organization_type != "ngo":
        raise HTTPException(status_code=403, detail="A valid NGO organization is required.")
    return organization


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    value = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(value))


def calculate_match_score(donation: Donation, ngo: Organization) -> tuple[int, list[str]]:
    explanations: list[str] = []
    score = 0

    category = (
        donation.category.value
        if hasattr(donation.category, "value")
        else str(donation.category)
    )
    required_categories = []
    if ngo.required_categories:
        try:
            required_categories = json.loads(ngo.required_categories)
        except json.JSONDecodeError:
            required_categories = []
    if category in required_categories:
        score += 30
        explanations.append("Food category matches the NGO's requirements.")
    elif required_categories:
        explanations.append("Food category is outside the NGO's listed requirements.")
    else:
        score += 15
        explanations.append("NGO requirements do not specify a category; category match is neutral.")

    if ngo.demand_quantity is not None:
        quantity = float(donation.quantity)
        unit = donation.unit.value if hasattr(donation.unit, "value") else str(donation.unit)
        if unit == (ngo.demand_unit or unit) and quantity >= ngo.demand_quantity:
            score += 20
            explanations.append("Available quantity meets the NGO's requested demand.")
        elif quantity >= ngo.demand_quantity:
            score += 12
            explanations.append("Available quantity is sufficient, but units differ from the NGO demand.")
        else:
            explanations.append("Available quantity is below the NGO's requested demand.")
    else:
        score += 10
        explanations.append("NGO demand is unspecified; quantity match is neutral.")

    deadline = _as_utc(donation.pickup_deadline)
    hours = (deadline - _utc_now()).total_seconds() / 3600
    if hours <= 0:
        explanations.append("The donation pickup deadline has passed.")
    elif hours >= 6:
        score += 20
        explanations.append("Pickup deadline allows at least six hours for coordination.")
    elif hours >= 2:
        score += 15
        explanations.append("Pickup deadline is suitable for short-term coordination.")
    else:
        score += 8
        explanations.append("Pickup deadline is close; prompt pickup is required.")

    if ngo.latitude is not None and ngo.longitude is not None:
        restaurant_lat = restaurant_lon = None
        if donation.organization is not None:
            restaurant_lat = donation.organization.latitude
            restaurant_lon = donation.organization.longitude
        if restaurant_lat is not None and restaurant_lon is not None:
            distance = _haversine_km(ngo.latitude, ngo.longitude, restaurant_lat, restaurant_lon)
            preferred = ngo.preferred_pickup_radius_km
            if preferred is not None and distance <= preferred:
                score += 20
                explanations.append(f"NGO is within its preferred pickup area ({distance:.1f} km away).")
            elif preferred is not None and distance <= preferred * 2:
                score += 12
                explanations.append(f"NGO is within an extended area ({distance:.1f} km away).")
            else:
                score += 5
                explanations.append(f"Pickup distance is {distance:.1f} km; coordinates are available.")
        else:
            score += 8
            explanations.append("Restaurant coordinates are unavailable; proximity is unknown.")
    else:
        if ngo.pincode and donation.organization and ngo.pincode == donation.organization.pincode:
            score += 20
            explanations.append("NGO and restaurant share the same pincode.")
        elif ngo.city and donation.organization and ngo.city.lower() == donation.organization.city.lower():
            score += 12
            explanations.append("NGO and restaurant are in the same city.")
        else:
            score += 8
            explanations.append("Reliable coordinates are unavailable; proximity is unknown.")

    if ngo.is_available and ngo.is_verified:
        score += 10
        explanations.append("NGO is verified and currently available.")
    elif ngo.is_available:
        score += 7
        explanations.append("NGO is available, although organization verification is pending.")
    else:
        explanations.append("NGO is currently unavailable.")

    return min(100, max(0, score)), explanations


def expire_overdue_donations(db: Session) -> None:
    db.execute(
        update(Donation)
        .where(
            Donation.status.in_([DonationStatus.AVAILABLE, DonationStatus.MATCHED]),
            Donation.pickup_deadline <= _utc_now(),
        )
        .values(status=DonationStatus.EXPIRED)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def _donation_read(db: Session, donation: Donation, ngo: Organization) -> NgoDonationRead:
    match = db.scalar(
        select(NgoMatch).where(
            NgoMatch.donation_id == donation.id,
            NgoMatch.ngo_organization_id == ngo.id,
        )
    )
    accepted_name = None
    if donation.accepted_ngo_organization_id is not None:
        accepted_org = db.get(Organization, donation.accepted_ngo_organization_id)
        accepted_name = accepted_org.name if accepted_org else None
    data = NgoDonationRead.model_validate(donation)
    data.accepted_ngo_name = accepted_name
    if match is not None:
        data.match_score = int(round(match.score))
        data.match_explanations = json.loads(match.explanations)
    return data


def list_available_donations(db: Session, user: User) -> list[NgoDonationRead]:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    donations = list(db.scalars(
        select(Donation)
        .where(
            Donation.status.in_([DonationStatus.AVAILABLE, DonationStatus.MATCHED]),
            Donation.accepted_ngo_organization_id.is_(None),
            Donation.pickup_deadline > _utc_now(),
        )
        .order_by(Donation.pickup_deadline.asc(), Donation.created_at.desc())
    ).all())
    return [_donation_read(db, donation, ngo) for donation in donations]


def generate_matches(db: Session, user: User) -> list[NgoDonationRead]:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    available = list(db.scalars(
        select(Donation).where(
            Donation.status.in_([DonationStatus.AVAILABLE, DonationStatus.MATCHED]),
            Donation.accepted_ngo_organization_id.is_(None),
            Donation.pickup_deadline > _utc_now(),
        )
    ).all())
    matched_donations = []
    for donation in available:
        score, explanations = calculate_match_score(donation, ngo)
        existing = db.scalar(
            select(NgoMatch).where(
                NgoMatch.donation_id == donation.id,
                NgoMatch.ngo_organization_id == ngo.id,
            )
        )
        if existing is not None:
            if existing.status != "rejected":
                existing.status = "matched"
                existing.score = score
                existing.explanations = json.dumps(explanations)
                if score >= 50:
                    matched_donations.append(donation)
        else:
            db.add(NgoMatch(
                donation_id=donation.id,
                ngo_organization_id=ngo.id,
                status="matched",
                score=score,
                explanations=json.dumps(explanations),
            ))
            if score >= 50:
                matched_donations.append(donation)
        if score >= 50:
            donation.status = DonationStatus.MATCHED
    db.commit()
    return [_donation_read(db, donation, ngo) for donation in matched_donations]


def get_ngo_donation(db: Session, user: User, donation_id: int) -> NgoDonationRead:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found.")
    if donation.status in {DonationStatus.CANCELLED, DonationStatus.EXPIRED}:
        raise HTTPException(404, "Donation not found.")
    if donation.accepted_ngo_organization_id not in (None, ngo.id):
        raise HTTPException(404, "Donation not found.")
    return _donation_read(db, donation, ngo)


def accept_donation(db: Session, user: User, donation_id: int) -> NgoDonationRead:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    donation = db.get(Donation, donation_id)
    if donation is None:
        raise HTTPException(404, "Donation not found.")
    if donation.status in {DonationStatus.EXPIRED, DonationStatus.CANCELLED}:
        raise HTTPException(409, "This donation is expired or cancelled.")
    if _as_utc(donation.pickup_deadline) <= _utc_now():
        raise HTTPException(409, "This donation is expired.")
    if donation.status not in _AVAILABLE_STATUSES:
        raise HTTPException(409, "Only available or matched donations can be accepted.")

    result = db.execute(
        update(Donation)
        .where(
            Donation.id == donation_id,
            Donation.status.in_([DonationStatus.AVAILABLE, DonationStatus.MATCHED]),
            Donation.accepted_ngo_organization_id.is_(None),
            Donation.pickup_deadline > _utc_now(),
        )
        .values(status=DonationStatus.ACCEPTED, accepted_ngo_organization_id=ngo.id)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "This donation was already accepted by another NGO.")

    score, explanations = calculate_match_score(donation, ngo)
    match = db.scalar(
        select(NgoMatch).where(
            NgoMatch.donation_id == donation_id,
            NgoMatch.ngo_organization_id == ngo.id,
        )
    )
    if match is None:
        db.add(NgoMatch(
            donation_id=donation_id,
            ngo_organization_id=ngo.id,
            status="accepted",
            score=score,
            explanations=json.dumps(explanations),
        ))
    else:
        match.status = "accepted"
        match.score = score
        match.explanations = json.dumps(explanations)
    from backend.app.models.delivery import DeliveryTask
    existing_task = db.scalar(
        select(DeliveryTask).where(DeliveryTask.donation_id == donation_id)
    )
    if existing_task is None:
        db.add(DeliveryTask(donation_id=donation_id))
    db.commit()
    db.refresh(donation)
    return _donation_read(db, donation, ngo)


def reject_match(db: Session, user: User, donation_id: int) -> None:
    ngo = get_ngo_organization(db, user)
    match = db.scalar(
        select(NgoMatch).where(
            NgoMatch.donation_id == donation_id,
            NgoMatch.ngo_organization_id == ngo.id,
        )
    )
    if match is None:
        raise HTTPException(404, "Match not found.")
    if match.status == "accepted":
        raise HTTPException(409, "An accepted match cannot be rejected.")
    match.status = "rejected"
    db.commit()


def list_accepted_donations(db: Session, user: User) -> list[NgoDonationRead]:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    donations = list(db.scalars(
        select(Donation)
        .where(
            Donation.accepted_ngo_organization_id == ngo.id,
            Donation.status.notin_([DonationStatus.CANCELLED, DonationStatus.EXPIRED]),
        )
        .order_by(Donation.updated_at.desc())
    ).all())
    return [_donation_read(db, donation, ngo) for donation in donations]


def get_ngo_overview(db: Session, user: User) -> NgoOverviewRead:
    ngo = get_ngo_organization(db, user)
    expire_overdue_donations(db)
    available = db.scalar(select(func.count(Donation.id)).where(
        Donation.status.in_([DonationStatus.AVAILABLE, DonationStatus.MATCHED]),
        Donation.accepted_ngo_organization_id.is_(None),
        Donation.pickup_deadline > _utc_now(),
    )) or 0
    matched = db.scalar(select(func.count(NgoMatch.id)).where(
        NgoMatch.ngo_organization_id == ngo.id,
        NgoMatch.status == "matched",
    )) or 0
    accepted = db.scalar(select(func.count(Donation.id)).where(
        Donation.accepted_ngo_organization_id == ngo.id,
        Donation.status.in_([
            DonationStatus.ACCEPTED,
            DonationStatus.VOLUNTEER_ASSIGNED,
            DonationStatus.PICKED_UP,
        ]),
    )) or 0
    delivered = db.scalar(select(func.count(Donation.id)).where(
        Donation.accepted_ngo_organization_id == ngo.id,
        Donation.status == DonationStatus.DELIVERED,
    )) or 0
    active = db.scalar(select(func.count(Donation.id)).where(
        Donation.accepted_ngo_organization_id == ngo.id,
        Donation.status.in_([
            DonationStatus.ACCEPTED,
            DonationStatus.VOLUNTEER_ASSIGNED,
            DonationStatus.PICKED_UP,
        ]),
    )) or 0
    return NgoOverviewRead(
        ngo_name=ngo.name,
        available_donations=available,
        matched_donations=matched,
        accepted_donations=accepted,
        delivered_donations=delivered,
        active_donations=active,
    )


def get_ngo_profile(db: Session, user: User) -> NgoProfileRead:
    ngo = get_ngo_organization(db, user)
    categories = []
    if ngo.required_categories:
        try:
            categories = json.loads(ngo.required_categories)
        except json.JSONDecodeError:
            categories = []
    return NgoProfileRead(
        organization_id=ngo.id,
        organization_name=ngo.name,
        organization_type=ngo.organization_type,
        description=ngo.description,
        address=ngo.address,
        city=ngo.city,
        state=ngo.state,
        pincode=ngo.pincode,
        latitude=ngo.latitude,
        longitude=ngo.longitude,
        contact_number=ngo.contact_number,
        is_verified=ngo.is_verified,
        required_categories=categories,
        demand_quantity=ngo.demand_quantity,
        demand_unit=ngo.demand_unit,
        preferred_pickup_radius_km=ngo.preferred_pickup_radius_km,
        is_available=ngo.is_available,
    )

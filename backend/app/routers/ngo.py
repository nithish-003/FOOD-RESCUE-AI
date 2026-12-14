"""NGO donation discovery and acceptance endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.enums import UserRole
from backend.app.models.user import User
from backend.app.schemas.ngo import (
    NgoDonationRead,
    NgoOverviewRead,
    NgoProfileRead,
)
from backend.app.schemas.volunteer import DeliveryConfirmation, VolunteerTaskRead
from backend.app.services.ngo_service import (
    accept_donation,
    generate_matches,
    get_ngo_donation,
    get_ngo_overview,
    get_ngo_profile,
    list_accepted_donations,
    list_available_donations,
    reject_match,
)
from backend.app.utils.dependencies import require_roles


router = APIRouter(prefix="/api/ngos", tags=["NGO"])
ngo_only = require_roles(UserRole.NGO)

# Short alias kept for clients that use the singular NGO API prefix.
alias_router = APIRouter(prefix="/api/ngo", tags=["NGO"])


@router.get("/overview", response_model=NgoOverviewRead)
def ngo_overview(
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> NgoOverviewRead:
    return get_ngo_overview(db, current_user)


@router.get("/profile", response_model=NgoProfileRead)
def ngo_profile(
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> NgoProfileRead:
    return get_ngo_profile(db, current_user)


@router.get("/donations/available", response_model=list[NgoDonationRead])
def available_donations(
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> list[NgoDonationRead]:
    return list_available_donations(db, current_user)


@router.get("/donations/matched", response_model=list[NgoDonationRead])
def matched_donations(
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> list[NgoDonationRead]:
    return generate_matches(db, current_user)


@router.get("/donations/accepted", response_model=list[NgoDonationRead])
def accepted_donations(
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> list[NgoDonationRead]:
    return list_accepted_donations(db, current_user)


@router.get("/donations/{donation_id}", response_model=NgoDonationRead)
def donation_detail(
    donation_id: int = Path(gt=0),
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> NgoDonationRead:
    return get_ngo_donation(db, current_user, donation_id)


@router.post("/donations/{donation_id}/accept", response_model=NgoDonationRead)
def accept_available_donation(
    donation_id: int = Path(gt=0),
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> NgoDonationRead:
    return accept_donation(db, current_user, donation_id)


@router.post("/donations/{donation_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_available_match(
    donation_id: int = Path(gt=0),
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
) -> None:
    reject_match(db, current_user, donation_id)


@router.post("/donations/{donation_id}/confirm", response_model=VolunteerTaskRead)
def confirm_donation_delivery(
    request: DeliveryConfirmation,
    donation_id: int = Path(gt=0),
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
):
    from backend.app.services.volunteer_service import confirm_delivery
    return confirm_delivery(db, current_user, donation_id, request.confirmation)


@alias_router.get("/overview", response_model=NgoOverviewRead)
def alias_ngo_overview(current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> NgoOverviewRead:
    return get_ngo_overview(db, current_user)


@alias_router.get("/profile", response_model=NgoProfileRead)
def alias_ngo_profile(current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> NgoProfileRead:
    return get_ngo_profile(db, current_user)


@alias_router.get("/donations/available", response_model=list[NgoDonationRead])
def alias_available(current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> list[NgoDonationRead]:
    return list_available_donations(db, current_user)


@alias_router.get("/donations/matched", response_model=list[NgoDonationRead])
def alias_matched(current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> list[NgoDonationRead]:
    return generate_matches(db, current_user)


@alias_router.get("/donations/accepted", response_model=list[NgoDonationRead])
def alias_accepted(current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> list[NgoDonationRead]:
    return list_accepted_donations(db, current_user)


@alias_router.get("/donations/{donation_id}", response_model=NgoDonationRead)
def alias_detail(donation_id: int = Path(gt=0), current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> NgoDonationRead:
    return get_ngo_donation(db, current_user, donation_id)


@alias_router.post("/donations/{donation_id}/accept", response_model=NgoDonationRead)
def alias_accept(donation_id: int = Path(gt=0), current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> NgoDonationRead:
    return accept_donation(db, current_user, donation_id)


@alias_router.post("/donations/{donation_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def alias_reject(donation_id: int = Path(gt=0), current_user: User = Depends(ngo_only), db: Session = Depends(get_db)) -> None:
    reject_match(db, current_user, donation_id)


@alias_router.post("/donations/{donation_id}/confirm", response_model=VolunteerTaskRead)
def alias_confirm(
    request: DeliveryConfirmation,
    donation_id: int = Path(gt=0),
    current_user: User = Depends(ngo_only),
    db: Session = Depends(get_db),
):
    from backend.app.services.volunteer_service import confirm_delivery
    return confirm_delivery(db, current_user, donation_id, request.confirmation)

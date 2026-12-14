"""Public discovery and administrator management APIs."""

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.enums import DonationStatus, FoodCategory
from backend.app.models.user import User
from backend.app.schemas.admin import (
    AdminActivityRead,
    AdminOverviewRead,
    AdminReportRead,
    DonationModerationUpdate,
    OrganizationModerationUpdate,
    UserActivationUpdate,
    UserAdminPage,
)
from backend.app.schemas.public import (
    ImpactRead,
    PublicDonationPage,
    PublicDonationRead,
    PublicNgoPage,
    PublicNgoRead,
)
from backend.app.services.platform_service import (
    get_admin_activity,
    get_admin_overview,
    get_admin_report,
    get_impact,
    get_public_donation,
    get_public_ngo,
    list_admin_donations,
    list_admin_users,
    list_public_donations,
    list_public_ngos,
    moderate_donation,
    moderate_organization,
    set_user_active,
)
from backend.app.utils.dependencies import require_roles, get_current_user


public_router = APIRouter(prefix="/api/public", tags=["Public"])
admin_router = APIRouter(prefix="/api/admin", tags=["Admin"])


@public_router.get("/donations", response_model=PublicDonationPage)
def public_donations(
    category: FoodCategory | None = None,
    location: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_public_donations(
        db,
        category=category,
        location=location,
        page=page,
        page_size=page_size,
    )


@public_router.get("/donations/{donation_id}", response_model=PublicDonationRead)
def public_donation_detail(
    donation_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    return get_public_donation(db, donation_id)


@public_router.get("/ngos", response_model=PublicNgoPage)
def public_ngos(
    location: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return list_public_ngos(
        db,
        location=location,
        page=page,
        page_size=page_size,
    )


@public_router.get("/ngos/{ngo_id}", response_model=PublicNgoRead)
def public_ngo_detail(
    ngo_id: int = Path(gt=0),
    db: Session = Depends(get_db),
):
    return get_public_ngo(db, ngo_id)


@public_router.get("/impact", response_model=ImpactRead)
def public_impact(db: Session = Depends(get_db)):
    return get_impact(db)


@admin_router.get("/overview", response_model=AdminOverviewRead)
def admin_overview(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return get_admin_overview(db, current_user)


@admin_router.get("/users", response_model=UserAdminPage)
def admin_users(
    role: str | None = Query(default=None, max_length=20),
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return list_admin_users(
        db,
        current_user,
        role=role,
        search=search,
        page=page,
        page_size=page_size,
    )


@admin_router.patch("/users/{user_id}/active")
def admin_set_user_active(
    request: UserActivationUpdate,
    user_id: int = Path(gt=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return set_user_active(
        db,
        current_user,
        user_id,
        request.is_active,
        request.is_verified,
    )


@admin_router.get("/donations")
def admin_donations(
    status: DonationStatus | None = None,
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return list_admin_donations(
        db,
        current_user,
        status_value=status,
        search=search,
        page=page,
        page_size=page_size,
    )


@admin_router.patch("/donations/{donation_id}/moderate")
def admin_moderate_donation(
    request: DonationModerationUpdate,
    donation_id: int = Path(gt=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return moderate_donation(db, current_user, donation_id, request.status)


@admin_router.patch("/organizations/{organization_id}/moderate")
def admin_moderate_organization(
    request: OrganizationModerationUpdate,
    organization_id: int = Path(gt=0),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return moderate_organization(
        db,
        current_user,
        organization_id,
        is_verified=request.is_verified,
        is_available=request.is_available,
    )


@admin_router.get("/activity", response_model=list[AdminActivityRead])
def admin_activity(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return get_admin_activity(db, current_user, limit)


@admin_router.get("/reports", response_model=AdminReportRead)
def admin_report(
    period_days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return get_admin_report(db, current_user, period_days)

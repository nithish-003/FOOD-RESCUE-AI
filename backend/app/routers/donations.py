"""Restaurant donation and food-image endpoints."""

from pathlib import Path
from secrets import token_hex

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Path as PathParameter,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models.enums import DonationStatus, UserRole
from backend.app.models.user import User
from backend.app.schemas.donation import (
    DonationCreate,
    DonationOverviewRead,
    DonationRead,
    DonationUpdate,
    UploadedImageRead,
)
from backend.app.services.donation_service import (
    cancel_donation,
    create_donation,
    get_owned_donation,
    get_restaurant_organization,
    get_restaurant_overview,
    list_restaurant_donations,
    resolve_owned_image_path,
    update_donation,
)
from backend.app.utils.dependencies import require_roles
from backend.app.utils.image_validation import validate_image_content


router = APIRouter(prefix="/api/donations", tags=["Donations"])

_IMAGE_FORMATS = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
}
@router.post(
    "/images",
    response_model=UploadedImageRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_food_image(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> UploadedImageRead:
    get_restaurant_organization(db, current_user)
    extension = Path(file.filename or "").suffix.lower()
    image_format = _IMAGE_FORMATS.get(extension)
    if image_format is None:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload a JPG, JPEG, PNG, or WEBP image.",
        )

    expected_format, expected_content_type = image_format
    if file.content_type != expected_content_type:
        await file.close()
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Image content type must match the selected image format.",
        )

    try:
        content = await file.read(settings.MAX_UPLOAD_SIZE + 1)
    finally:
        await file.close()

    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image exceeds the configured upload-size limit.",
        )
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="The uploaded image is empty.",
        )
    validate_image_content(content, expected_format, settings.MAX_UPLOAD_SIZE)

    filename = f"u{current_user.id}_{token_hex(16)}{extension}"
    upload_root = settings.UPLOAD_DIR.resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    image_path = (upload_root / filename).resolve()
    if image_path.parent != upload_root:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The image path is invalid.",
        )
    with image_path.open("xb") as image_file:
        image_file.write(content)

    return UploadedImageRead(
        image_path=filename,
        image_url=f"/api/donations/images/{filename}",
    )


@router.get(
    "/images/{filename}",
    response_class=FileResponse,
    include_in_schema=True,
)
def read_food_image(
    filename: str,
    current_user: User = Depends(require_roles(UserRole.RESTAURANT, UserRole.NGO)),
    db: Session = Depends(get_db),
) -> FileResponse:
    if current_user.role == UserRole.RESTAURANT.value:
        get_restaurant_organization(db, current_user)
        image_path = resolve_owned_image_path(
            current_user,
            filename,
            missing_status=status.HTTP_404_NOT_FOUND,
        )
    else:
        from backend.app.models.donation import Donation
        from backend.app.models.organization import Organization
        from sqlalchemy import select
        ngo = db.get(Organization, current_user.organization_id)
        donation = db.scalar(select(Donation).where(Donation.image_path == filename))
        if (
            donation is None
            or ngo is None
            or (
                donation.accepted_ngo_organization_id not in (None, ngo.id)
                and donation.status not in (DonationStatus.AVAILABLE, DonationStatus.MATCHED)
            )
        ):
            raise HTTPException(status_code=404, detail="The uploaded food image was not found.")
        upload_root = settings.UPLOAD_DIR.resolve()
        image_path = (upload_root / filename).resolve()
        if image_path.parent != upload_root or not image_path.is_file():
            raise HTTPException(status_code=404, detail="The uploaded food image was not found.")
    extension = image_path.suffix.lower()
    media_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }[extension]
    return FileResponse(
        image_path,
        media_type=media_type,
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/mine", response_model=list[DonationRead])
def read_my_donations(
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> list[DonationRead]:
    return list_restaurant_donations(db, current_user)


@router.get("/overview", response_model=DonationOverviewRead)
def read_restaurant_overview(
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> DonationOverviewRead:
    return get_restaurant_overview(db, current_user)


@router.post(
    "/",
    response_model=DonationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_restaurant_donation(
    request: DonationCreate,
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> DonationRead:
    return create_donation(db, current_user, request)


@router.get("/{donation_id}", response_model=DonationRead)
def read_donation(
    donation_id: int = PathParameter(gt=0),
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> DonationRead:
    return get_owned_donation(db, current_user, donation_id)


@router.patch("/{donation_id}", response_model=DonationRead)
def edit_donation(
    request: DonationUpdate,
    donation_id: int = PathParameter(gt=0),
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> DonationRead:
    return update_donation(db, current_user, donation_id, request)


@router.delete(
    "/{donation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_donation(
    donation_id: int = PathParameter(gt=0),
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> Response:
    cancel_donation(db, current_user, donation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

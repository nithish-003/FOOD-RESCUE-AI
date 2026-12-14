"""Restaurant-only food image analysis endpoint."""

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.config import settings
from backend.app.database import get_db
from backend.app.models.enums import UserRole
from backend.app.models.user import User
from backend.app.schemas.food_analyzer import FoodAnalysisRead
from backend.app.services.donation_service import get_restaurant_organization
from backend.app.services.food_analyzer_service import analyze_food_image
from backend.app.utils.dependencies import require_roles
from backend.app.utils.image_validation import validate_image_content


router = APIRouter(prefix="/api/food-analyzer", tags=["AI Food Analyzer"])

_IMAGE_FORMATS = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
}


@router.post("/analyze", response_model=FoodAnalysisRead)
async def analyze_food(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(UserRole.RESTAURANT)),
    db: Session = Depends(get_db),
) -> FoodAnalysisRead:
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

    validate_image_content(content, expected_format, settings.MAX_UPLOAD_SIZE)
    return await analyze_food_image(content, expected_content_type)

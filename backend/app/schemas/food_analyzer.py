"""Pydantic schemas for AI food image analysis."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.models.enums import FoodCategory, QuantityUnit


FOOD_SAFETY_WARNING = (
    "AI suggestions are estimates based on the image only. AI cannot verify "
    "food freshness, safety, ingredients, allergens, or storage conditions. "
    "The restaurant must verify all food details and handling conditions "
    "before donating."
)


class FoodAnalysisRead(BaseModel):
    model_config = ConfigDict(extra="forbid")

    food_name: str | None = Field(default=None, max_length=150)
    food_category: FoodCategory | None = None
    description: str | None = Field(default=None, max_length=3000)
    estimated_quantity: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    estimated_unit: QuantityUnit | None = None
    handling_suggestions: str | None = Field(default=None, max_length=2000)
    confidence: str | None = Field(default=None, max_length=100)
    uncertainty_notes: str | None = Field(default=None, max_length=2000)
    safety_warning: str = FOOD_SAFETY_WARNING

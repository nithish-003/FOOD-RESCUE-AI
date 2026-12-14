"""Google Gemini-backed, in-memory food image analysis."""

import base64
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from fastapi import HTTPException, status

from backend.app.config import settings
from backend.app.models.enums import FoodCategory, QuantityUnit
from backend.app.schemas.food_analyzer import (
    FOOD_SAFETY_WARNING,
    FoodAnalysisRead,
)


_CATEGORY_ALIASES = {
    "prepared_meals": FoodCategory.PREPARED_MEALS,
    "prepared meal": FoodCategory.PREPARED_MEALS,
    "prepared meals": FoodCategory.PREPARED_MEALS,
    "meal": FoodCategory.PREPARED_MEALS,
    "bakery": FoodCategory.BAKERY,
    "bread": FoodCategory.BAKERY,
    "baked": FoodCategory.BAKERY,
    "produce": FoodCategory.PRODUCE,
    "vegetable": FoodCategory.PRODUCE,
    "vegetables": FoodCategory.PRODUCE,
    "fruit": FoodCategory.PRODUCE,
    "fruits": FoodCategory.PRODUCE,
    "dairy": FoodCategory.DAIRY,
    "milk": FoodCategory.DAIRY,
    "cheese": FoodCategory.DAIRY,
    "packaged": FoodCategory.PACKAGED,
    "packaged food": FoodCategory.PACKAGED,
    "packaged foods": FoodCategory.PACKAGED,
    "other": FoodCategory.OTHER,
}

_UNIT_ALIASES = {
    "servings": QuantityUnit.SERVINGS,
    "serving": QuantityUnit.SERVINGS,
    "portions": QuantityUnit.PORTIONS,
    "portion": QuantityUnit.PORTIONS,
    "kg": QuantityUnit.KG,
    "kilograms": QuantityUnit.KG,
    "kilogram": QuantityUnit.KG,
    "g": QuantityUnit.G,
    "grams": QuantityUnit.G,
    "gram": QuantityUnit.G,
    "boxes": QuantityUnit.BOXES,
    "box": QuantityUnit.BOXES,
    "trays": QuantityUnit.TRAYS,
    "tray": QuantityUnit.TRAYS,
    "packages": QuantityUnit.PACKAGES,
    "package": QuantityUnit.PACKAGES,
    "liters": QuantityUnit.LITERS,
    "litres": QuantityUnit.LITERS,
    "liter": QuantityUnit.LITERS,
    "litre": QuantityUnit.LITERS,
}

_CERTIFICATION_CLAIMS = re.compile(
    r"\b(?:safe to eat|certified safe|guaranteed safe|fresh and safe|"
    r"allergen[- ]free|free from (?:allergens|contamination)|"
    r"no (?:allergens|contamination)|unexpired|expiry date|"
    r"storage temperature|preparation time)\b",
    re.IGNORECASE,
)

_ANALYSIS_PROMPT = """\
Analyze the supplied food image and return only a valid JSON object.
The object must contain exactly these keys:
food_name, food_category, description, estimated_quantity,
estimated_unit, handling_suggestions, confidence, uncertainty_notes.
Use null when a value cannot be visually determined. Do not guess.
food_category must be one of: prepared_meals, bakery, produce, dairy,
packaged, other.
estimated_unit must be one of: servings, portions, kg, g, boxes, trays,
packages, liters.
estimated_quantity must be null or a positive number.
confidence must be null or a short uncertainty level such as high, medium,
low, or unknown.
handling_suggestions must contain only general handling/storage guidance,
not claims about this item's actual temperature or condition.
Never certify that the food is safe to eat. Never claim freshness or an
expiry date from the image. Never guarantee allergens or contamination
absence. Never infer hidden ingredients or verified nutrition facts.
"""


def map_food_category(value: Any) -> FoodCategory | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower().replace("-", " ").replace("_", " ")
    return _CATEGORY_ALIASES.get(normalized)


def map_quantity_unit(value: Any) -> QuantityUnit | None:
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower().replace("-", " ").replace("_", " ")
    return _UNIT_ALIASES.get(normalized)


def _clean_optional_text(value: Any, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        return None
    return cleaned[:max_length]


def _valid_quantity(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        quantity = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if quantity <= 0:
        return None
    return quantity


def _extract_response_text(payload: dict[str, Any]) -> str:
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned an invalid response.",
        )
    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned an incomplete response.",
        )
    text = "".join(
        part["text"] for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned an empty response.",
        )
    return text


def _parse_analysis_json(text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
        if fenced:
            try:
                parsed = json.loads(fenced.group(1))
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="The image analysis provider returned invalid output.",
                ) from exc
        else:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The image analysis provider returned invalid output.",
            )
    if not isinstance(parsed, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned invalid output.",
        )

    required = {
        "food_name",
        "food_category",
        "description",
        "estimated_quantity",
        "estimated_unit",
        "handling_suggestions",
        "confidence",
        "uncertainty_notes",
    }
    if not required.issubset(parsed):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned incomplete output.",
        )
    return parsed


async def analyze_food_image(
    image_bytes: bytes,
    mime_type: str,
) -> FoodAnalysisRead:
    api_key = settings.GEMINI_API_KEY
    if api_key is None or not api_key.get_secret_value().strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "AI image analysis is not configured. Set GEMINI_API_KEY in "
                "the server .env file and restart the application."
            ),
        )

    model = settings.GEMINI_MODEL.strip() or "gemini-2.0-flash"
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    request_body = {
        "contents": [{
            "parts": [
                {"text": _ANALYSIS_PROMPT},
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                },
            ]
        }],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    headers = {
        "x-goog-api-key": api_key.get_secret_value(),
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(
            timeout=settings.GEMINI_TIMEOUT_SECONDS,
        ) as client:
            response = await client.post(url, headers=headers, json=request_body)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="The image analysis provider timed out. Please try again.",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider could not be reached.",
        ) from exc

    if response.status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The image analysis provider is rate limited. Please try again later.",
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned an error.",
        )

    try:
        payload = response.json()
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned invalid output.",
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image analysis provider returned invalid output.",
        )

    raw = _parse_analysis_json(_extract_response_text(payload))
    combined_text = " ".join(
        str(raw.get(key) or "")
        for key in (
            "food_name",
            "description",
            "handling_suggestions",
            "uncertainty_notes",
        )
    )
    uncertainty = _clean_optional_text(raw.get("uncertainty_notes"), 2000)
    description = _clean_optional_text(raw.get("description"), 3000)
    handling = _clean_optional_text(raw.get("handling_suggestions"), 2000)
    if _CERTIFICATION_CLAIMS.search(combined_text):
        description = None
        handling = None
        uncertainty = (
            (uncertainty + " " if uncertainty else "")
            + "The provider output was reviewed for unsupported safety claims."
        ).strip()

    return FoodAnalysisRead(
        food_name=_clean_optional_text(raw.get("food_name"), 150),
        food_category=map_food_category(raw.get("food_category")),
        description=description,
        estimated_quantity=_valid_quantity(raw.get("estimated_quantity")),
        estimated_unit=map_quantity_unit(raw.get("estimated_unit")),
        handling_suggestions=handling,
        confidence=_clean_optional_text(raw.get("confidence"), 100),
        uncertainty_notes=uncertainty,
        safety_warning=FOOD_SAFETY_WARNING,
    )

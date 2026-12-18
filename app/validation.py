"""Input validation helpers for PaletteVault API."""

from __future__ import annotations

from typing import Any

from .colors import normalize_hex

MAX_NAME_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 500
MAX_CATEGORY_LENGTH = 40
MIN_COLORS = 2
MAX_COLORS = 8
MAX_TAGS = 10
MAX_TAG_LENGTH = 30

ALLOWED_CATEGORIES = ("ui", "brand", "nature", "pastel", "dark", "retro", "general")


class ValidationError(ValueError):
    """Raised when an API payload fails validation."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


def validate_colors(raw_colors: Any) -> list[str]:
    """Validate and normalize a list of HEX color codes."""
    if not isinstance(raw_colors, list):
        raise ValidationError("colors must be a list of HEX color strings", "colors")
    if len(raw_colors) < MIN_COLORS or len(raw_colors) > MAX_COLORS:
        raise ValidationError(
            f"colors must contain between {MIN_COLORS} and {MAX_COLORS} items", "colors"
        )
    normalized: list[str] = []
    for item in raw_colors:
        try:
            normalized.append(normalize_hex(item))
        except ValueError as exc:
            raise ValidationError(str(exc), "colors") from exc
    return normalized


def validate_tags(raw_tags: Any) -> list[str]:
    """Validate and deduplicate optional tag list."""
    if raw_tags is None:
        return []
    if not isinstance(raw_tags, list):
        raise ValidationError("tags must be a list of strings", "tags")
    if len(raw_tags) > MAX_TAGS:
        raise ValidationError(f"tags must not contain more than {MAX_TAGS} items", "tags")
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw_tags:
        if not isinstance(item, str):
            raise ValidationError("each tag must be a string", "tags")
        tag = item.strip().lower()
        if not tag:
            continue
        if len(tag) > MAX_TAG_LENGTH:
            raise ValidationError(
                f"each tag length must not exceed {MAX_TAG_LENGTH} characters", "tags"
            )
        if tag not in seen:
            seen.add(tag)
            cleaned.append(tag)
    return cleaned


def validate_palette_payload(payload: Any, *, partial: bool = False) -> dict[str, Any]:
    """Validate create (partial=False) or update (partial=True) palette payload."""
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object")

    result: dict[str, Any] = {}

    if not partial or "name" in payload:
        name = payload.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("name is required and must be a non-empty string", "name")
        name = name.strip()
        if len(name) > MAX_NAME_LENGTH:
            raise ValidationError(
                f"name length must not exceed {MAX_NAME_LENGTH} characters", "name"
            )
        result["name"] = name

    if "description" in payload:
        description = payload.get("description")
        if description is None:
            result["description"] = ""
        elif not isinstance(description, str):
            raise ValidationError("description must be a string", "description")
        elif len(description) > MAX_DESCRIPTION_LENGTH:
            raise ValidationError(
                f"description length must not exceed {MAX_DESCRIPTION_LENGTH} characters",
                "description",
            )
        else:
            result["description"] = description.strip()
    elif not partial:
        result["description"] = ""

    if not partial or "colors" in payload:
        result["colors"] = validate_colors(payload.get("colors"))

    if "category" in payload:
        category = payload.get("category")
        if category is None or category == "":
            result["category"] = "general"
        elif not isinstance(category, str):
            raise ValidationError("category must be a string", "category")
        else:
            cleaned_cat = category.strip().lower()
            if len(cleaned_cat) > MAX_CATEGORY_LENGTH:
                raise ValidationError(
                    f"category length must not exceed {MAX_CATEGORY_LENGTH} characters",
                    "category",
                )
            result["category"] = cleaned_cat or "general"
    elif not partial:
        result["category"] = "general"

    if "tags" in payload:
        result["tags"] = validate_tags(payload.get("tags"))
    elif not partial:
        result["tags"] = []

    if "is_favorite" in payload:
        fav = payload.get("is_favorite")
        if not isinstance(fav, bool):
            raise ValidationError("is_favorite must be a boolean", "is_favorite")
        result["is_favorite"] = fav
    elif not partial:
        result["is_favorite"] = False

    if partial and not result:
        raise ValidationError("At least one updatable field must be provided")

    return result

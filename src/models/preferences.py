"""User preference validation and normalization."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.config import get_default_top_k, get_max_top_k
from src.ingestion.constants import CITY_ALIASES
from src.ingestion.preprocess import normalize_cuisine_token

_MAX_EXTRAS = 10
_MAX_EXTRA_LEN = 40
_DEFAULT_MIN_RATING = 3.5


class BudgetBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class UserPreferences(BaseModel):
    """Validated user preferences for restaurant filtering / recommendation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    location: str = Field(..., min_length=1, description="City or locality")
    budget: BudgetBand
    cuisine: str | None = None
    min_rating: float = _DEFAULT_MIN_RATING
    extras: list[str] = Field(default_factory=list)
    top_k: int | None = None

    @field_validator("location", mode="before")
    @classmethod
    def _normalize_location(cls, value: Any) -> str:
        if value is None:
            raise ValueError("location is required")
        text = " ".join(str(value).split())
        if not text:
            raise ValueError("location must not be empty")
        # Canonicalize known city aliases (Bengaluru → Bangalore) while
        # preserving locality queries like "Koramangala".
        key = text.lower()
        if key in CITY_ALIASES:
            return CITY_ALIASES[key]
        return text

    @field_validator("budget", mode="before")
    @classmethod
    def _normalize_budget(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("budget is required")
        if isinstance(value, BudgetBand):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {b.value for b in BudgetBand}:
                return normalized
        raise ValueError("budget must be one of: low, medium, high")

    @field_validator("cuisine", mode="before")
    @classmethod
    def _normalize_cuisine(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = " ".join(str(value).split())
        if not text:
            return None
        return normalize_cuisine_token(text) or None

    @field_validator("min_rating", mode="before")
    @classmethod
    def _coerce_min_rating(cls, value: Any) -> Any:
        if value is None or value == "":
            return _DEFAULT_MIN_RATING
        return value

    @field_validator("min_rating")
    @classmethod
    def _clamp_min_rating(cls, value: float) -> float:
        return float(min(5.0, max(0.0, value)))

    @field_validator("extras", mode="before")
    @classmethod
    def _normalize_extras(cls, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list):
            raise ValueError("extras must be a list of strings")

        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            tag = " ".join(str(item).strip().lower().split())
            if not tag:
                continue
            tag = tag[:_MAX_EXTRA_LEN]
            if tag in seen:
                continue
            seen.add(tag)
            cleaned.append(tag)
            if len(cleaned) >= _MAX_EXTRAS:
                break
        return cleaned

    @field_validator("top_k", mode="before")
    @classmethod
    def _coerce_top_k(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        return value

    @model_validator(mode="after")
    def _apply_top_k_defaults(self) -> UserPreferences:
        max_top_k = get_max_top_k()
        default = get_default_top_k()
        if self.top_k is None:
            self.top_k = default
        elif self.top_k < 1:
            self.top_k = 1
        elif self.top_k > max_top_k:
            self.top_k = max_top_k
        return self

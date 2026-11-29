"""Parse and ground LLM JSON into RecommendationResult."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from src.models.recommendation import RecommendationItem, RecommendationResult
from src.models.restaurant import Restaurant

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class LLMRecommendationItem(BaseModel):
    """Raw item shape expected from the model before grounding."""

    model_config = ConfigDict(extra="ignore")

    id: str
    name: str | None = None
    rank: int | None = None
    cuisine: str | None = None
    rating: float | None = None
    estimated_cost: str | None = None
    explanation: str | None = None

    @field_validator("id", mode="before")
    @classmethod
    def _coerce_id(cls, value: Any) -> str:
        if value is None:
            raise ValueError("id is required")
        return str(value).strip()


class LLMRecommendationPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str | None = ""
    recommendations: list[LLMRecommendationItem] = Field(default_factory=list)


class ResponseParseError(ValueError):
    """Raised when model output cannot be parsed into the expected contract."""


def strip_json_fences(text: str) -> str:
    """Remove optional markdown code fences around JSON."""
    stripped = text.strip()
    match = _FENCE_RE.search(stripped)
    if match:
        return match.group(1).strip()
    return stripped


def _primary_cuisine(restaurant: Restaurant, fallback: str | None = None) -> str:
    if restaurant.cuisines:
        return restaurant.cuisines[0]
    if fallback:
        return fallback
    return "unknown"


def _estimated_cost(restaurant: Restaurant, fallback: str | None = None) -> str:
    if restaurant.budget_band:
        return restaurant.budget_band
    if fallback in {"low", "medium", "high"}:
        return fallback  # type: ignore[return-value]
    return "unknown"


class ResponseParser:
    """Strict JSON parse + ground recommendations to the shortlist by id."""

    def parse(
        self,
        raw_text: str,
        shortlist: list[Restaurant],
        *,
        top_k: int,
        model: str | None = None,
    ) -> RecommendationResult:
        if not raw_text or not str(raw_text).strip():
            raise ResponseParseError("Empty LLM response.")

        cleaned = strip_json_fences(raw_text)
        try:
            payload = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ResponseParseError(f"LLM response is not valid JSON: {exc}") from exc

        try:
            parsed = LLMRecommendationPayload.model_validate(payload)
        except ValidationError as exc:
            raise ResponseParseError(f"LLM JSON failed schema validation: {exc}") from exc

        if not parsed.recommendations:
            raise ResponseParseError("LLM JSON missing recommendations.")

        by_id = {r.id: r for r in shortlist}
        grounded: list[RecommendationItem] = []
        seen: set[str] = set()

        # Prefer explicit rank, then original list order.
        ordered = sorted(
            enumerate(parsed.recommendations),
            key=lambda pair: (
                pair[1].rank is None,
                pair[1].rank if pair[1].rank is not None else 10**9,
                pair[0],
            ),
        )

        for _, item in ordered:
            restaurant = by_id.get(item.id)
            if restaurant is None:
                continue
            if item.id in seen:
                continue
            seen.add(item.id)

            explanation = (item.explanation or "").strip()
            if not explanation:
                explanation = (
                    f"{restaurant.name} matches your filters based on rating "
                    f"and location."
                )

            grounded.append(
                RecommendationItem(
                    id=restaurant.id,
                    name=restaurant.name,
                    rank=0,  # reassigned below
                    cuisine=_primary_cuisine(restaurant, item.cuisine),
                    rating=restaurant.rating if restaurant.rating is not None else item.rating,
                    estimated_cost=_estimated_cost(restaurant, item.estimated_cost),
                    explanation=explanation,
                    restaurant=restaurant,
                )
            )
            if len(grounded) >= top_k:
                break

        if not grounded:
            raise ResponseParseError(
                "No recommendations matched the candidate shortlist ids."
            )

        for index, item in enumerate(grounded, start=1):
            item.rank = index

        summary = (parsed.summary or "").strip()
        if not summary:
            names = ", ".join(r.name for r in grounded[:3])
            summary = f"Top picks for you: {names}."

        return RecommendationResult(
            summary=summary,
            recommendations=grounded,
            model=model,
            used_fallback=False,
        )

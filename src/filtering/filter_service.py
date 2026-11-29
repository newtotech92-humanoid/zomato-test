"""Deterministic restaurant filtering → candidate shortlist."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from src.config import get_candidate_limit
from src.ingestion.constants import BUDGET_LOW_MAX, BUDGET_MEDIUM_MAX, CITY_ALIASES
from src.ingestion.load_dataset import get_catalog
from src.ingestion.preprocess import normalize_cuisine_token
from src.models.preferences import BudgetBand, UserPreferences
from src.models.restaurant import Restaurant

logger = logging.getLogger(__name__)

# Representative cost targets used for within-band "cost fit" sorting.
_BAND_COST_TARGET: dict[str, float] = {
    BudgetBand.LOW.value: BUDGET_LOW_MAX / 2,  # 250
    BudgetBand.MEDIUM.value: (BUDGET_LOW_MAX + BUDGET_MEDIUM_MAX) / 2,  # 750
    BudgetBand.HIGH.value: BUDGET_MEDIUM_MAX + 500,  # 1500
}


class FilterResult(BaseModel):
    """Outcome of applying hard filters (+ soft extras ranking)."""

    model_config = ConfigDict(extra="forbid")

    restaurants: list[Restaurant] = Field(default_factory=list)
    message: str | None = None
    matched_count: int = 0
    candidate_limit: int = 0

    @property
    def is_empty(self) -> bool:
        return len(self.restaurants) == 0


def _normalize_location_query(location: str) -> str:
    key = " ".join(location.strip().lower().split())
    return CITY_ALIASES.get(key, key).lower()


def matches_location(restaurant_location: str, query: str) -> bool:
    """
    Case-insensitive contains match.

    ``Bangalore`` matches ``Indiranagar, Bangalore``. Locality queries like
    ``Koramangala`` match ``Koramangala 5th Block, Bangalore``.
    City aliases (``Bengaluru`` → ``Bangalore``) are applied to the query.
    """
    haystack = " ".join(str(restaurant_location).lower().split())
    needle = _normalize_location_query(query)
    if not needle:
        return False
    if needle in haystack:
        return True
    # Also try alias tokens appearing inside the restaurant location.
    for alias, canonical in CITY_ALIASES.items():
        if alias in needle or needle == canonical.lower():
            if alias in haystack or canonical.lower() in haystack:
                # Only accept city-wide alias hit when the query is the city itself.
                if needle in {alias, canonical.lower()}:
                    return True
    return False


def matches_cuisine(restaurant_cuisines: list[str], cuisine: str | None) -> bool:
    """Require exact normalized tag equality (not naive substring)."""
    if not cuisine:
        return True
    wanted = normalize_cuisine_token(cuisine)
    if not wanted:
        return True
    tags = {normalize_cuisine_token(tag) for tag in restaurant_cuisines}
    return wanted in tags


def extras_soft_score(attributes: list[str], extras: list[str]) -> int:
    """Count overlapping extras ↔ attribute tags (soft signal only)."""
    if not extras:
        return 0
    attr_set = {" ".join(str(a).lower().split()) for a in attributes}
    score = 0
    for extra in extras:
        key = " ".join(extra.lower().split())
        if not key:
            continue
        if key in attr_set:
            score += 1
            continue
        # Allow contains either way for tags like "casual dining".
        if any(key in attr or attr in key for attr in attr_set if attr):
            score += 1
    return score


def _cost_fit_distance(cost: float | None, budget: BudgetBand) -> float:
    if cost is None or pd.isna(cost):
        return float("inf")
    target = _BAND_COST_TARGET[budget.value]
    return abs(float(cost) - target)


class FilterService:
    """Apply hard preference constraints and build a ranked shortlist."""

    def __init__(
        self,
        catalog: pd.DataFrame | None = None,
        *,
        candidate_limit: int | None = None,
    ) -> None:
        self._catalog = catalog
        self._candidate_limit = candidate_limit

    @property
    def candidate_limit(self) -> int:
        return self._candidate_limit if self._candidate_limit is not None else get_candidate_limit()

    def _get_catalog(self) -> pd.DataFrame:
        if self._catalog is not None:
            return self._catalog
        return get_catalog()

    def filter(self, prefs: UserPreferences) -> FilterResult:
        """
        Filter the catalog to a deterministic shortlist.

        Hard filters: location, budget_band, cuisine (if set), min_rating.
        Soft extras influence sort order only (never drop).
        """
        limit = self.candidate_limit
        catalog = self._get_catalog()

        if catalog is None or catalog.empty:
            logger.error("Filter invoked with empty catalog.")
            return FilterResult(
                restaurants=[],
                message="Restaurant catalog is empty. Load data before filtering.",
                matched_count=0,
                candidate_limit=limit,
            )

        rows: list[dict[str, Any]] = []
        for _, row in catalog.iterrows():
            band = row.get("budget_band")
            if band is None or (isinstance(band, float) and pd.isna(band)):
                continue
            if str(band) != prefs.budget.value:
                continue

            rating = row.get("rating")
            if rating is None or (isinstance(rating, float) and pd.isna(rating)):
                # Unrated rows never satisfy a numeric min_rating filter.
                continue
            if float(rating) < prefs.min_rating:
                continue

            location = str(row.get("location", ""))
            if not matches_location(location, prefs.location):
                continue

            cuisines = row.get("cuisines") or []
            if isinstance(cuisines, str):
                try:
                    cuisines = json.loads(cuisines)
                except json.JSONDecodeError:
                    cuisines = []
            if not matches_cuisine(list(cuisines), prefs.cuisine):
                continue

            attributes = row.get("attributes") or []
            if isinstance(attributes, str):
                try:
                    attributes = json.loads(attributes)
                except json.JSONDecodeError:
                    attributes = []

            soft = extras_soft_score(list(attributes), prefs.extras)
            cost = row.get("cost_for_two")
            if cost is not None and pd.isna(cost):
                cost = None

            restaurant = Restaurant.from_row(row)
            rows.append(
                {
                    "restaurant": restaurant,
                    "soft_score": soft,
                    "rating": float(rating),
                    "cost_fit": _cost_fit_distance(
                        float(cost) if cost is not None else None,
                        prefs.budget,
                    ),
                    "id": restaurant.id,
                }
            )

        matched_count = len(rows)
        if matched_count == 0:
            cuisine_note = f" cuisine={prefs.cuisine}" if prefs.cuisine else ""
            return FilterResult(
                restaurants=[],
                message=(
                    "No restaurants matched your preferences "
                    f"(location={prefs.location}, budget={prefs.budget.value},"
                    f"{cuisine_note} min_rating>={prefs.min_rating}). "
                    "Try a broader location, a different budget band, "
                    "or a lower minimum rating."
                ),
                matched_count=0,
                candidate_limit=limit,
            )

        rows.sort(
            key=lambda item: (
                -item["soft_score"],
                -item["rating"],
                item["cost_fit"],
                item["id"],
            )
        )
        shortlist = [item["restaurant"] for item in rows[:limit]]
        return FilterResult(
            restaurants=shortlist,
            message=None,
            matched_count=matched_count,
            candidate_limit=limit,
        )


def filter_restaurants(
    prefs: UserPreferences,
    catalog: pd.DataFrame | None = None,
    *,
    candidate_limit: int | None = None,
) -> FilterResult:
    """Convenience wrapper: ``filter(prefs) → FilterResult``."""
    return FilterService(catalog=catalog, candidate_limit=candidate_limit).filter(prefs)

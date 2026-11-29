"""Deterministic restaurant filtering."""

from src.filtering.filter_service import (
    FilterResult,
    FilterService,
    extras_soft_score,
    filter_restaurants,
    matches_cuisine,
    matches_location,
)

__all__ = [
    "FilterResult",
    "FilterService",
    "extras_soft_score",
    "filter_restaurants",
    "matches_cuisine",
    "matches_location",
]

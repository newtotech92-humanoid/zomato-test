"""Canonical restaurant record."""

from __future__ import annotations

import json
from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field


class Restaurant(BaseModel):
    """Normalized restaurant used across filtering and recommendation."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    location: str
    cuisines: list[str] = Field(default_factory=list)
    cost_for_two: float | None = None
    budget_band: str | None = None
    rating: float | None = None
    votes: int | None = None
    attributes: list[str] = Field(default_factory=list)

    @classmethod
    def from_row(cls, row: Any) -> Restaurant:
        """Build from a pandas Series / mapping."""
        data = row.to_dict() if isinstance(row, pd.Series) else dict(row)

        cuisines = data.get("cuisines") or []
        if isinstance(cuisines, str):
            try:
                cuisines = json.loads(cuisines)
            except json.JSONDecodeError:
                cuisines = [c.strip() for c in cuisines.split(",") if c.strip()]

        attributes = data.get("attributes") or []
        if isinstance(attributes, str):
            try:
                attributes = json.loads(attributes)
            except json.JSONDecodeError:
                attributes = [a.strip() for a in attributes.split(",") if a.strip()]

        cost = data.get("cost_for_two")
        if cost is not None and pd.isna(cost):
            cost = None

        votes = data.get("votes")
        if votes is not None and pd.isna(votes):
            votes = None
        elif votes is not None:
            votes = int(votes)

        band = data.get("budget_band")
        if band is not None and pd.isna(band):
            band = None

        rating = data.get("rating")
        if rating is not None and pd.isna(rating):
            rating = None
        elif rating is not None:
            rating = float(rating)

        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            location=str(data["location"]),
            cuisines=list(cuisines),
            cost_for_two=float(cost) if cost is not None else None,
            budget_band=str(band) if band is not None else None,
            rating=rating,
            votes=votes,
            attributes=list(attributes),
        )

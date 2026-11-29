"""LLM recommendation response contracts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from src.models.restaurant import Restaurant


class RecommendationItem(BaseModel):
    """One ranked recommendation returned to callers / UI."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    rank: int
    cuisine: str
    rating: float | None = None
    estimated_cost: str
    explanation: str
    restaurant: Restaurant | None = None


class RecommendationResult(BaseModel):
    """Parsed / grounded LLM recommendation payload."""

    model_config = ConfigDict(extra="forbid")

    summary: str = ""
    recommendations: list[RecommendationItem] = Field(default_factory=list)
    model: str | None = None
    used_fallback: bool = False
    message: str | None = None

    @property
    def is_empty(self) -> bool:
        return len(self.recommendations) == 0

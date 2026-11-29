"""HTTP request/response schemas for the recommendation API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    catalog_loaded: bool
    catalog_rows: int = 0
    model: str | None = None


class RecommendationOut(BaseModel):
    """Public recommendation row (no nested restaurant blob)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    rank: int
    cuisine: str
    rating: float | None = None
    estimated_cost: str
    explanation: str


class RecommendResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    summary: str = ""
    recommendations: list[RecommendationOut] = Field(default_factory=list)
    candidate_count: int = 0
    matched_count: int = 0
    model: str | None = None
    used_fallback: bool = False
    message: str | None = None


class MetaListResponse(BaseModel):
    items: list[str]
    count: int


class ErrorResponse(BaseModel):
    detail: str
    request_id: str | None = None

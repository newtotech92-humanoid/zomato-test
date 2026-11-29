"""Request-path orchestration: validate → filter → LLM → response."""

from __future__ import annotations

import logging
import uuid

from src.api.schemas import RecommendationOut, RecommendResponse
from src.filtering.filter_service import FilterService
from src.llm.client import LLMConfigError, LLMRequestError
from src.llm.engine import RecommendationEngine
from src.models.preferences import UserPreferences

logger = logging.getLogger(__name__)


def run_recommend_pipeline(
    prefs: UserPreferences,
    *,
    filter_service: FilterService,
    engine: RecommendationEngine,
    request_id: str | None = None,
) -> RecommendResponse:
    """
    Full recommendation path.

    Empty filter shortlist returns early without calling the LLM.
    """
    rid = request_id or str(uuid.uuid4())
    filtered = filter_service.filter(prefs)

    if filtered.is_empty:
        return RecommendResponse(
            request_id=rid,
            summary="",
            recommendations=[],
            candidate_count=0,
            matched_count=0,
            model=getattr(engine.client, "model", None),
            used_fallback=False,
            message=filtered.message,
        )

    try:
        result = engine.recommend(prefs, filtered.restaurants)
    except (LLMRequestError, LLMConfigError):
        # Propagate for the route layer to map to HTTP 503 when fallback is off.
        raise

    recommendations = [
        RecommendationOut(
            id=item.id,
            name=item.name,
            rank=item.rank,
            cuisine=item.cuisine,
            rating=item.rating,
            estimated_cost=item.estimated_cost,
            explanation=item.explanation,
        )
        for item in result.recommendations
    ]

    logger.info(
        "recommend request_id=%s matched=%s shortlist=%s returned=%s fallback=%s",
        rid,
        filtered.matched_count,
        len(filtered.restaurants),
        len(recommendations),
        result.used_fallback,
    )

    return RecommendResponse(
        request_id=rid,
        summary=result.summary,
        recommendations=recommendations,
        candidate_count=len(filtered.restaurants),
        matched_count=filtered.matched_count,
        model=result.model or getattr(engine.client, "model", None),
        used_fallback=result.used_fallback,
        message=result.message,
    )

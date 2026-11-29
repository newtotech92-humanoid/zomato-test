"""HTTP routes for health, meta helpers, and recommendations."""

from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from src.api.deps import AppState, get_engine, get_filter_service, require_ready
from src.api.pipeline import run_recommend_pipeline
from src.api.schemas import (
    ErrorResponse,
    HealthResponse,
    MetaListResponse,
    RecommendResponse,
)
from src.config import get_llm_model
from src.filtering.filter_service import FilterService
from src.llm.client import LLMConfigError, LLMRequestError
from src.llm.engine import RecommendationEngine
from src.models.preferences import UserPreferences

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health(state: Annotated[AppState, Depends(require_ready)]) -> HealthResponse:
    rows = 0 if state.catalog is None else len(state.catalog)
    return HealthResponse(
        status="ok",
        catalog_loaded=True,
        catalog_rows=rows,
        model=state.model_name or get_llm_model(),
    )


@router.get(
    "/meta/cuisines",
    response_model=MetaListResponse,
    tags=["meta"],
)
def list_cuisines(state: Annotated[AppState, Depends(require_ready)]) -> MetaListResponse:
    assert state.catalog is not None
    cuisines: set[str] = set()
    for value in state.catalog["cuisines"].tolist():
        if isinstance(value, list):
            cuisines.update(str(c).strip().lower() for c in value if str(c).strip())
    items = sorted(cuisines)
    return MetaListResponse(items=items, count=len(items))


@router.get(
    "/meta/locations",
    response_model=MetaListResponse,
    tags=["meta"],
)
def list_locations(state: Annotated[AppState, Depends(require_ready)]) -> MetaListResponse:
    """Return Bangalore localities only (no city-level Bangalore/Bengaluru entry)."""
    assert state.catalog is not None
    from src.ingestion.preprocess import locality_label

    localities: set[str] = set()
    for loc in state.catalog["location"].tolist():
        if loc is None or not str(loc).strip():
            continue
        label = locality_label(str(loc))
        if label:
            localities.add(label)
    items = sorted(localities, key=str.lower)
    return MetaListResponse(items=items, count=len(items))


@router.post(
    "/recommend",
    response_model=RecommendResponse,
    responses={
        400: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["recommend"],
)
def recommend(
    prefs: UserPreferences,
    filter_service: Annotated[FilterService, Depends(get_filter_service)],
    engine: Annotated[RecommendationEngine, Depends(get_engine)],
) -> RecommendResponse:
    """
    Validate preferences → filter shortlist → Groq rank/explain → response.

    Empty shortlists return ``200`` with an empty recommendations list and
    **do not** call the LLM.
    """
    request_id = str(uuid.uuid4())
    try:
        return run_recommend_pipeline(
            prefs,
            filter_service=filter_service,
            engine=engine,
            request_id=request_id,
        )
    except (LLMRequestError, LLMConfigError) as exc:
        logger.exception("LLM hard failure request_id=%s", request_id)
        raise HTTPException(
            status_code=503,
            detail=str(exc),
            headers={"X-Request-ID": request_id},
        ) from exc

"""Application state and FastAPI dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated

import pandas as pd
from fastapi import Depends, HTTPException, Request

from src.filtering.filter_service import FilterService
from src.llm.client import LLMClient
from src.llm.engine import RecommendationEngine


@dataclass
class AppState:
    """Process-level composition root state (catalog loaded once)."""

    catalog: pd.DataFrame | None = None
    filter_service: FilterService | None = None
    engine: RecommendationEngine | None = None
    model_name: str | None = None
    ready: bool = False
    startup_error: str | None = None
    # Extra bookkeeping for tests / observability.
    catalog_load_count: int = 0
    meta: dict = field(default_factory=dict)


def get_app_state(request: Request) -> AppState:
    state = getattr(request.app.state, "app_state", None)
    if state is None:
        raise HTTPException(status_code=503, detail="Application state is not initialized.")
    return state


def require_ready(state: Annotated[AppState, Depends(get_app_state)]) -> AppState:
    if not state.ready or state.catalog is None or state.filter_service is None:
        detail = state.startup_error or "Restaurant catalog is not loaded."
        raise HTTPException(status_code=503, detail=detail)
    return state


def get_filter_service(state: Annotated[AppState, Depends(require_ready)]) -> FilterService:
    assert state.filter_service is not None
    return state.filter_service


def get_engine(state: Annotated[AppState, Depends(require_ready)]) -> RecommendationEngine:
    if state.engine is None:
        # Lazy default; tests may inject a mock engine on AppState.
        state.engine = RecommendationEngine(client=LLMClient())
        state.model_name = state.engine.client.model
    return state.engine

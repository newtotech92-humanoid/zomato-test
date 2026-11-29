"""FastAPI composition root and process entrypoint."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.deps import AppState
from src.api.routes import router
from src.config import get_cors_origins, get_llm_model
from src.filtering.filter_service import FilterService
from src.ingestion.load_dataset import get_catalog
from src.llm.client import LLMClient
from src.llm.engine import RecommendationEngine
from src.ui import INDEX_HTML, STATIC_DIR

logger = logging.getLogger(__name__)


def create_app(
    *,
    catalog: Any | None = None,
    engine: RecommendationEngine | None = None,
    load_catalog_on_startup: bool = True,
) -> FastAPI:
    """
    Build the FastAPI application.

    Parameters are injectable for tests (pass a fixture catalog / mock engine
    and set ``load_catalog_on_startup=False``).
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        state = AppState()
        app.state.app_state = state
        try:
            if catalog is not None:
                frame = catalog
                state.catalog_load_count = 0
            elif load_catalog_on_startup:
                frame = get_catalog()
                state.catalog_load_count = 1
            else:
                frame = None

            if frame is None or getattr(frame, "empty", True):
                raise RuntimeError("Restaurant catalog is empty or missing.")

            state.catalog = frame
            state.filter_service = FilterService(catalog=frame)
            state.engine = engine or RecommendationEngine(client=LLMClient())
            state.model_name = state.engine.client.model or get_llm_model()
            state.ready = True
            logger.info(
                "App ready catalog_rows=%s model=%s",
                len(frame),
                state.model_name,
            )
        except Exception as exc:  # noqa: BLE001
            state.ready = False
            state.startup_error = str(exc)
            logger.exception("Application startup failed: %s", exc)
            # Re-raise so uvicorn fails fast when catalog cannot load.
            raise

        yield

    app = FastAPI(
        title="Platewise — Restaurant Recommendation API",
        description=(
            "Filter Zomato restaurants by preferences, then rank and explain "
            "candidates with Groq. Open `/` for the demo UI."
        ),
        version="0.5.0",
        lifespan=lifespan,
    )

    cors_origins = get_cors_origins()
    allow_all = cors_origins == ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if allow_all else cors_origins,
        allow_credentials=not allow_all,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    def ui_home() -> FileResponse:
        return FileResponse(INDEX_HTML)

    return app


def main() -> None:
    """Run the API + UI with uvicorn: ``python -m src.app``.

    Honours ``HOST`` (default ``127.0.0.1``) and ``PORT`` (default ``8000``).
    Production on Railway should prefer the Procfile / start command
    ``uvicorn src.app:app --host 0.0.0.0 --port $PORT``.
    """
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1").strip() or "127.0.0.1"
    raw_port = os.getenv("PORT", "8000").strip() or "8000"
    try:
        port = int(raw_port)
    except ValueError:
        port = 8000

    uvicorn.run(
        "src.app:create_app",
        factory=True,
        host=host,
        port=port,
        reload=False,
    )


# ASGI callable for ``uvicorn src.app:app``
app = create_app()


if __name__ == "__main__":
    main()

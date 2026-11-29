"""Load the Hugging Face Zomato dataset and expose a cached catalog."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from src.ingestion.constants import (
    CACHE_SCHEMA_VERSION,
    CANONICAL_COLUMNS,
    DEFAULT_CACHE_PATH,
    HF_DATASET_ID,
    HF_SPLIT,
)
from src.ingestion.preprocess import (
    deserialize_catalog_from_parquet,
    preprocess_dataframe,
    serialize_catalog_for_parquet,
)

logger = logging.getLogger(__name__)

_catalog_cache: pd.DataFrame | None = None


def _resolve_cache_path(cache_path: str | Path | None = None) -> Path:
    load_dotenv()
    raw = cache_path or os.getenv("DATA_CACHE_PATH", DEFAULT_CACHE_PATH)
    path = Path(raw)
    if not path.is_absolute():
        # Resolve relative to project root (parent of src/).
        project_root = Path(__file__).resolve().parents[2]
        path = project_root / path
    return path


def load_raw_dataset(dataset_id: str = HF_DATASET_ID, split: str = HF_SPLIT) -> pd.DataFrame:
    """Download/load the raw Hugging Face dataset as a DataFrame."""
    try:
        from datasets import load_dataset
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "The `datasets` package is required to download the catalog. "
            "Install dependencies with: pip install -r requirements.txt"
        ) from exc

    try:
        dataset = load_dataset(dataset_id, split=split)
    except Exception as exc:  # noqa: BLE001 — surface a clear startup error
        raise RuntimeError(
            f"Failed to load Hugging Face dataset '{dataset_id}' "
            f"(split='{split}'): {exc}"
        ) from exc

    frame = dataset.to_pandas()
    if frame.empty:
        raise RuntimeError(f"Hugging Face dataset '{dataset_id}' returned zero rows.")
    return frame


def _cache_is_usable(path: Path) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    try:
        cached = pd.read_parquet(path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Cache at %s is unreadable (%s); will rebuild.", path, exc)
        return False

    missing = [col for col in CANONICAL_COLUMNS if col not in cached.columns]
    if missing:
        logger.warning(
            "Cache schema missing columns %s; will rebuild.",
            missing,
        )
        return False

    if "schema_version" in cached.columns:
        versions = cached["schema_version"].dropna().unique()
        if len(versions) != 1 or int(versions[0]) != CACHE_SCHEMA_VERSION:
            logger.warning(
                "Cache schema version mismatch (found %s, expected %s); will rebuild.",
                list(versions),
                CACHE_SCHEMA_VERSION,
            )
            return False
    elif CACHE_SCHEMA_VERSION != 1:
        # Older caches without schema_version are only accepted for v1.
        logger.warning("Cache missing schema_version; will rebuild.")
        return False

    return True


def _write_cache(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = serialize_catalog_for_parquet(df)
    serializable["schema_version"] = CACHE_SCHEMA_VERSION
    serializable.to_parquet(path, index=False)
    logger.info("Wrote restaurant catalog cache to %s (%s rows).", path, len(df))


def _read_cache(path: Path) -> pd.DataFrame:
    cached = pd.read_parquet(path)
    catalog = deserialize_catalog_from_parquet(cached)
    if catalog.empty:
        raise RuntimeError(f"Cached catalog at {path} is empty.")
    return catalog


def build_catalog(
    *,
    cache_path: str | Path | None = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """
    Build (or load from cache) the cleaned restaurant catalog.

    On first run (or when ``force_refresh`` / cache invalid): download from
    Hugging Face, preprocess, write Parquet cache, return DataFrame.
    """
    path = _resolve_cache_path(cache_path)

    if not force_refresh and _cache_is_usable(path):
        logger.info("Loading restaurant catalog from cache: %s", path)
        return _read_cache(path)

    logger.info("Building restaurant catalog from Hugging Face (%s).", HF_DATASET_ID)
    raw = load_raw_dataset()
    catalog = preprocess_dataframe(raw)
    _write_cache(catalog, path)
    return catalog


def get_catalog(
    *,
    cache_path: str | Path | None = None,
    force_refresh: bool = False,
    reload: bool = False,
) -> pd.DataFrame:
    """
    Return the in-memory restaurant catalog DataFrame.

    Loads from cache (or rebuilds) once per process unless ``reload`` /
    ``force_refresh`` is set.
    """
    global _catalog_cache

    if _catalog_cache is not None and not reload and not force_refresh:
        return _catalog_cache.copy()

    catalog = build_catalog(cache_path=cache_path, force_refresh=force_refresh)
    _catalog_cache = catalog
    return catalog.copy()


def clear_catalog_cache() -> None:
    """Drop the process-level in-memory catalog (tests / refresh)."""
    global _catalog_cache
    _catalog_cache = None

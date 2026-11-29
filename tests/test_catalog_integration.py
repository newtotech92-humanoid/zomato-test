"""Integration tests for catalog load + cache reuse."""

from pathlib import Path

import pandas as pd

from src.ingestion.constants import CANONICAL_COLUMNS
from src.ingestion.load_dataset import clear_catalog_cache, get_catalog
from src.ingestion.preprocess import preprocess_dataframe


def test_get_catalog_schema_and_rows(tmp_path: Path) -> None:
    clear_catalog_cache()
    cache_path = tmp_path / "restaurants.parquet"

    catalog = get_catalog(cache_path=cache_path)
    assert len(catalog) > 0
    assert list(catalog.columns) == CANONICAL_COLUMNS
    assert catalog["name"].notna().all()
    assert catalog["location"].notna().all()
    rated = catalog["rating"].dropna()
    assert len(rated) > 0
    assert rated.between(0, 5).all()
    # Keep unrated rows too (NEW / missing rate) — catalog should exceed rated-only size.
    assert len(catalog) >= 10000
    # Majority of rows should have a budget band after cost parsing.
    band_coverage = catalog["budget_band"].notna().mean()
    assert band_coverage >= 0.9
    assert cache_path.exists()


def test_second_load_uses_cache(tmp_path: Path, monkeypatch) -> None:
    clear_catalog_cache()
    cache_path = tmp_path / "restaurants.parquet"

    first = get_catalog(cache_path=cache_path)
    assert cache_path.exists()

    def fail_download(*_args, **_kwargs):
        raise AssertionError("Hugging Face download should not run when cache exists")

    monkeypatch.setattr(
        "src.ingestion.load_dataset.load_raw_dataset",
        fail_download,
    )
    clear_catalog_cache()
    second = get_catalog(cache_path=cache_path)

    assert len(second) == len(first)
    assert list(second.columns) == CANONICAL_COLUMNS


def test_preprocess_on_tiny_raw_fixture() -> None:
    raw = pd.DataFrame(
        [
            {
                "name": "Sample Cafe",
                "address": "Indiranagar, Bangalore",
                "location": "Indiranagar",
                "rate": "4.2/5",
                "votes": 42,
                "cuisines": "Cafe, Continental",
                "approx_cost(for two people)": "600",
                "online_order": "Yes",
                "book_table": "No",
                "rest_type": "Cafe",
                "listed_in(type)": "Cafes",
            }
        ]
    )
    catalog = preprocess_dataframe(raw)
    assert len(catalog) == 1
    assert catalog.iloc[0]["budget_band"] == "medium"

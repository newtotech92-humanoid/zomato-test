"""Unit tests for Phase 1 preprocessing helpers."""

import pandas as pd
import pytest

from src.ingestion.constants import BUDGET_LOW_MAX, BUDGET_MEDIUM_MAX
from src.ingestion.preprocess import (
    derive_budget_band,
    locality_label,
    normalize_cuisines,
    normalize_location,
    parse_cost,
    parse_rating,
    preprocess_dataframe,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("North Indian, Chinese", ["north indian", "chinese"]),
        ("Italian, Chinese, North Indian", ["italian", "chinese", "north indian"]),
        ("  Café , cafe ", ["cafe"]),
        ("BBQ, barbeque", ["bbq"]),
        ("", []),
        (None, []),
        (["Thai", " thai ", "Chinese"], ["thai", "chinese"]),
    ],
)
def test_normalize_cuisines(raw, expected) -> None:
    assert normalize_cuisines(raw) == expected


@pytest.mark.parametrize(
    ("cost", "expected"),
    [
        (0, "low"),
        (BUDGET_LOW_MAX, "low"),
        (BUDGET_LOW_MAX + 1, "medium"),
        (BUDGET_MEDIUM_MAX, "medium"),
        (BUDGET_MEDIUM_MAX + 1, "high"),
        (2500, "high"),
        (None, None),
        (-10, None),
    ],
)
def test_derive_budget_band(cost, expected) -> None:
    assert derive_budget_band(cost) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("4.1/5", 4.1),
        ("3.8 /5", 3.8),
        ("NEW", None),
        ("-", None),
        (None, None),
        (4.0, 4.0),
        ("6.0/5", None),
    ],
)
def test_parse_rating(raw, expected) -> None:
    assert parse_rating(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("800", 800.0),
        ("1,200", 1200.0),
        ("₹1,500", 1500.0),
        ("1,200 for two", 1200.0),
        (None, None),
        ("-", None),
        (-5, None),
    ],
)
def test_parse_cost(raw, expected) -> None:
    assert parse_cost(raw) == expected


def test_normalize_location_appends_city() -> None:
    assert normalize_location("Banashankari") == "Banashankari, Bangalore"
    assert normalize_location("Koramangala, Bangalore") == "Koramangala, Bangalore"
    assert normalize_location(None) is None


def test_preprocess_dataframe_maps_canonical_schema() -> None:
    raw = pd.DataFrame(
        [
            {
                "name": "Jalsa",
                "address": "Banashankari, Bangalore",
                "location": "Banashankari",
                "rate": "4.1/5",
                "votes": 100,
                "cuisines": "North Indian, Chinese",
                "approx_cost(for two people)": "800",
                "online_order": "Yes",
                "book_table": "Yes",
                "rest_type": "Casual Dining",
                "listed_in(type)": "Buffet",
            },
            {
                "name": "Bad Row",
                "address": "Somewhere",
                "location": None,
                "rate": "4.0/5",
                "votes": 10,
                "cuisines": "Italian",
                "approx_cost(for two people)": "500",
                "online_order": "No",
                "book_table": "No",
                "rest_type": "Cafe",
                "listed_in(type)": "Desserts",
            },
            {
                "name": "New Spot",
                "address": "BTM, Bangalore",
                "location": "BTM",
                "rate": "NEW",
                "votes": 5,
                "cuisines": "Fast Food",
                "approx_cost(for two people)": "300",
                "online_order": "Yes",
                "book_table": "No",
                "rest_type": "Quick Bites",
                "listed_in(type)": "Delivery",
            },
        ]
    )

    catalog = preprocess_dataframe(raw)
    assert list(catalog.columns) == [
        "id",
        "name",
        "location",
        "cuisines",
        "cost_for_two",
        "budget_band",
        "rating",
        "votes",
        "attributes",
    ]
    # Unrated (NEW) rows are kept; missing location is dropped.
    assert len(catalog) == 2
    names = set(catalog["name"])
    assert names == {"Jalsa", "New Spot"}
    jalsa = catalog.loc[catalog["name"] == "Jalsa"].iloc[0]
    assert jalsa["location"] == "Banashankari, Bangalore"
    assert jalsa["cuisines"] == ["north indian", "chinese"]
    assert jalsa["cost_for_two"] == 800.0
    assert jalsa["budget_band"] == "medium"
    assert jalsa["rating"] == 4.1
    assert "delivery" in jalsa["attributes"]
    assert "buffet" in jalsa["attributes"]
    new_spot = catalog.loc[catalog["name"] == "New Spot"].iloc[0]
    assert pd.isna(new_spot["rating"]) or new_spot["rating"] is None


def test_locality_label_strips_city() -> None:
    assert locality_label("Banashankari, Bangalore") == "Banashankari"
    assert locality_label("Koramangala 5th Block, Bangalore") == "Koramangala 5th Block"
    assert locality_label("Bangalore") == ""


def test_preprocess_deduplicates_keeping_higher_votes() -> None:
    raw = pd.DataFrame(
        [
            {
                "name": "Twin",
                "address": "A1",
                "location": "HSR",
                "rate": "4.0/5",
                "votes": 10,
                "cuisines": "Italian",
                "approx_cost(for two people)": "400",
                "online_order": "No",
                "book_table": "No",
                "rest_type": "Cafe",
                "listed_in(type)": "Desserts",
            },
            {
                "name": "Twin",
                "address": "A2",
                "location": "HSR",
                "rate": "4.5/5",
                "votes": 50,
                "cuisines": "Italian, Cafe",
                "approx_cost(for two people)": "450",
                "online_order": "Yes",
                "book_table": "No",
                "rest_type": "Cafe",
                "listed_in(type)": "Desserts",
            },
        ]
    )
    catalog = preprocess_dataframe(raw)
    assert len(catalog) == 1
    assert catalog.iloc[0]["votes"] == 50
    assert catalog.iloc[0]["rating"] == 4.5

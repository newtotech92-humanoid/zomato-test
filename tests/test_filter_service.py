"""Unit and fixture tests for FilterService."""

import pandas as pd
import pytest

from src.filtering.filter_service import (
    FilterService,
    extras_soft_score,
    filter_restaurants,
    matches_cuisine,
    matches_location,
)
from src.models.preferences import UserPreferences


def _catalog_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": "r1",
                "name": "Pasta House",
                "location": "Indiranagar, Bangalore",
                "cuisines": ["italian", "continental"],
                "cost_for_two": 800.0,
                "budget_band": "medium",
                "rating": 4.5,
                "votes": 200,
                "attributes": ["delivery", "casual dining"],
            },
            {
                "id": "r2",
                "name": "Budget Bites",
                "location": "BTM, Bangalore",
                "cuisines": ["north indian", "chinese"],
                "cost_for_two": 300.0,
                "budget_band": "low",
                "rating": 4.2,
                "votes": 80,
                "attributes": ["delivery", "quick bites"],
            },
            {
                "id": "r3",
                "name": "Steak Palace",
                "location": "Koramangala 5th Block, Bangalore",
                "cuisines": ["american", "steak"],
                "cost_for_two": 1800.0,
                "budget_band": "high",
                "rating": 4.8,
                "votes": 500,
                "attributes": ["book_table", "casual dining"],
            },
            {
                "id": "r4",
                "name": "Low Rated Italian",
                "location": "HSR, Bangalore",
                "cuisines": ["italian"],
                "cost_for_two": 700.0,
                "budget_band": "medium",
                "rating": 3.2,
                "votes": 20,
                "attributes": ["delivery"],
            },
            {
                "id": "r5",
                "name": "North Feast",
                "location": "Jayanagar, Bangalore",
                "cuisines": ["north indian"],
                "cost_for_two": 750.0,
                "budget_band": "medium",
                "rating": 4.1,
                "votes": 120,
                "attributes": ["reservations"],
            },
            {
                "id": "r6",
                "name": "Mysore Only",
                "location": "Mysore",
                "cuisines": ["italian"],
                "cost_for_two": 800.0,
                "budget_band": "medium",
                "rating": 4.9,
                "votes": 10,
                "attributes": ["delivery"],
            },
        ]
    )


@pytest.fixture
def catalog() -> pd.DataFrame:
    return _catalog_fixture()


def test_matches_location_contains_and_case() -> None:
    assert matches_location("Indiranagar, Bangalore", "bangalore")
    assert matches_location("Indiranagar, Bangalore", "Bangalore")
    assert matches_location("Koramangala 5th Block, Bangalore", "Koramangala")
    assert not matches_location("Mysore", "Bangalore")


def test_matches_location_bengaluru_alias() -> None:
    assert matches_location("Indiranagar, Bangalore", "Bengaluru")


def test_matches_cuisine_tag_equality_not_substring() -> None:
    assert matches_cuisine(["north indian", "chinese"], "north indian")
    assert matches_cuisine(["italian", "cafe"], "Italian")
    # Avoid false positive: "indian" must not match "north indian"
    assert not matches_cuisine(["north indian"], "indian")
    assert matches_cuisine(["italian"], None) is True


def test_extras_soft_score() -> None:
    assert extras_soft_score(["delivery", "casual dining"], ["delivery"]) == 1
    assert extras_soft_score(["book_table"], ["delivery"]) == 0


def test_location_filter_isolates_city(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="italian",
        min_rating=4.0,
    )
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    names = {r.name for r in result.restaurants}
    assert "Pasta House" in names
    assert "Mysore Only" not in names


def test_budget_filter_excludes_other_bands(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(location="Bangalore", budget="low", min_rating=0)
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    assert all(r.budget_band == "low" for r in result.restaurants)
    assert {r.name for r in result.restaurants} == {"Budget Bites"}


def test_cuisine_filter_optional(catalog: pd.DataFrame) -> None:
    with_cuisine = FilterService(catalog, candidate_limit=20).filter(
        UserPreferences(location="Bangalore", budget="medium", cuisine="italian", min_rating=0)
    )
    without = FilterService(catalog, candidate_limit=20).filter(
        UserPreferences(location="Bangalore", budget="medium", min_rating=0)
    )
    assert {r.name for r in with_cuisine.restaurants} == {"Pasta House", "Low Rated Italian"}
    assert len(without.restaurants) >= len(with_cuisine.restaurants)


def test_min_rating_inclusive_boundary(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="north indian",
        min_rating=4.1,
    )
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    assert [r.name for r in result.restaurants] == ["North Feast"]


def test_rating_just_below_min_excluded(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="italian",
        min_rating=4.0,
    )
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    assert [r.name for r in result.restaurants] == ["Pasta House"]


def test_empty_shortlist_message(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Atlantis",
        budget="medium",
        cuisine="italian",
        min_rating=4.0,
    )
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    assert result.is_empty
    assert result.message is not None
    assert "No restaurants matched" in result.message


def test_shortlist_truncated_to_candidate_limit(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium", min_rating=0)
    result = FilterService(catalog, candidate_limit=1).filter(prefs)
    assert len(result.restaurants) == 1
    assert result.matched_count >= 1
    assert result.candidate_limit == 1


def test_soft_extras_do_not_hard_exclude(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="italian",
        min_rating=4.0,
        extras=["rooftop-unicorn"],
    )
    result = FilterService(catalog, candidate_limit=20).filter(prefs)
    assert [r.name for r in result.restaurants] == ["Pasta House"]


def test_soft_extras_boost_sort_order(catalog: pd.DataFrame) -> None:
    # Higher-rated Italian without the requested extra should rank below a
    # lower-rated Italian that matches the soft extra.
    frame = catalog.copy()
    frame = pd.concat(
        [
            frame,
            pd.DataFrame(
                [
                    {
                        "id": "r7",
                        "name": "Fancy Italian",
                        "location": "MG Road, Bangalore",
                        "cuisines": ["italian"],
                        "cost_for_two": 950.0,
                        "budget_band": "medium",
                        "rating": 4.9,
                        "votes": 10,
                        "attributes": ["book_table"],
                    },
                    {
                        "id": "r8",
                        "name": "Delivery Italian",
                        "location": "Whitefield, Bangalore",
                        "cuisines": ["italian"],
                        "cost_for_two": 900.0,
                        "budget_band": "medium",
                        "rating": 4.0,
                        "votes": 10,
                        "attributes": ["delivery"],
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="italian",
        min_rating=4.0,
        extras=["delivery"],
    )
    result = FilterService(frame, candidate_limit=20).filter(prefs)
    assert result.restaurants[0].name == "Pasta House"  # soft match + higher rating
    assert result.restaurants[1].name == "Delivery Italian"
    assert "Fancy Italian" in {r.name for r in result.restaurants}


def test_filtering_is_deterministic(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium", min_rating=3.5)
    service = FilterService(catalog, candidate_limit=20)
    first = [r.id for r in service.filter(prefs).restaurants]
    second = [r.id for r in service.filter(prefs).restaurants]
    assert first == second


def test_known_restaurant_appears_for_matching_prefs(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(
        location="Indiranagar",
        budget="medium",
        cuisine="Italian",
        min_rating=4.0,
    )
    result = filter_restaurants(prefs, catalog=catalog, candidate_limit=20)
    assert any(r.name == "Pasta House" and r.id == "r1" for r in result.restaurants)


def test_exact_candidate_limit_no_off_by_one(catalog: pd.DataFrame) -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium", min_rating=0)
    # There are 3 medium-band Bangalore rows in the fixture.
    result = FilterService(catalog, candidate_limit=3).filter(prefs)
    assert len(result.restaurants) == 3
    assert result.matched_count == 3

"""Unit tests for UserPreferences validation."""

import pytest
from pydantic import ValidationError

from src.models.preferences import BudgetBand, UserPreferences


def test_valid_preferences_defaults() -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium")
    assert prefs.location == "Bangalore"
    assert prefs.budget == BudgetBand.MEDIUM
    assert prefs.cuisine is None
    assert prefs.min_rating == 3.5
    assert prefs.extras == []
    assert prefs.top_k == 5


def test_missing_location_rejected() -> None:
    with pytest.raises(ValidationError):
        UserPreferences(budget="low")  # type: ignore[call-arg]


def test_blank_location_rejected() -> None:
    with pytest.raises(ValidationError):
        UserPreferences(location="   ", budget="low")


def test_missing_budget_rejected() -> None:
    with pytest.raises(ValidationError):
        UserPreferences(location="Bangalore")  # type: ignore[call-arg]


def test_invalid_budget_rejected() -> None:
    with pytest.raises(ValidationError):
        UserPreferences(location="Bangalore", budget="rich")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Medium", BudgetBand.MEDIUM),
        ("HIGH", BudgetBand.HIGH),
        ("low", BudgetBand.LOW),
    ],
)
def test_budget_case_normalized(raw, expected) -> None:
    prefs = UserPreferences(location="Bangalore", budget=raw)
    assert prefs.budget == expected


def test_bengaluru_alias_normalized() -> None:
    prefs = UserPreferences(location="Bengaluru", budget="medium")
    assert prefs.location == "Bangalore"


def test_empty_cuisine_treated_as_omitted() -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium", cuisine="  ")
    assert prefs.cuisine is None


def test_cuisine_normalized() -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium", cuisine="Italian")
    assert prefs.cuisine == "italian"


def test_min_rating_clamped() -> None:
    low = UserPreferences(location="Bangalore", budget="low", min_rating=-1)
    high = UserPreferences(location="Bangalore", budget="low", min_rating=9)
    assert low.min_rating == 0.0
    assert high.min_rating == 5.0


def test_min_rating_string_coerced() -> None:
    prefs = UserPreferences(location="Bangalore", budget="low", min_rating="4.0")
    assert prefs.min_rating == 4.0


def test_top_k_capped_and_floored() -> None:
    huge = UserPreferences(location="Bangalore", budget="low", top_k=1000)
    zero = UserPreferences(location="Bangalore", budget="low", top_k=0)
    assert huge.top_k == 10
    assert zero.top_k == 1


def test_extras_truncated_and_normalized() -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="low",
        extras=[" Delivery ", "DELIVERY", "x" * 100] + [f"tag{i}" for i in range(20)],
    )
    assert prefs.extras[0] == "delivery"
    assert "delivery" in prefs.extras
    assert len(prefs.extras[1]) == 40  # truncated
    assert len(prefs.extras) <= 10

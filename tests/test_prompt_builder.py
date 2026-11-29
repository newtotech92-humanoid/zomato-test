"""Unit tests for LLM prompt construction."""

from src.llm.prompt_builder import PromptBuilder, build_messages
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant


def _sample_shortlist() -> list[Restaurant]:
    return [
        Restaurant(
            id="abc123",
            name="Pasta House",
            location="Indiranagar, Bangalore",
            cuisines=["italian", "continental"],
            cost_for_two=800,
            budget_band="medium",
            rating=4.5,
            votes=100,
            attributes=["delivery"],
        ),
        Restaurant(
            id="def456",
            name="Roma Cafe",
            location="HSR, Bangalore",
            cuisines=["italian", "cafe"],
            cost_for_two=700,
            budget_band="medium",
            rating=4.2,
            votes=50,
            attributes=["cafe"],
        ),
    ]


def test_prompt_contains_prefs_and_candidate_ids() -> None:
    prefs = UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="Italian",
        min_rating=4.0,
        extras=["delivery"],
        top_k=3,
    )
    messages = build_messages(prefs, _sample_shortlist())
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert "ONLY" in messages[0]["content"] or "only" in messages[0]["content"].lower()

    user = messages[1]["content"]
    assert "Bangalore" in user
    assert "medium" in user
    assert "italian" in user
    assert "abc123" in user
    assert "def456" in user
    assert "Pasta House" in user
    assert "top_k" in user


def test_prompt_builder_class_matches_helper() -> None:
    prefs = UserPreferences(location="Bangalore", budget="low", top_k=2)
    shortlist = _sample_shortlist()
    assert PromptBuilder().build(prefs, shortlist) == build_messages(prefs, shortlist)


def test_prompt_handles_unicode_and_quotes() -> None:
    prefs = UserPreferences(location="Bangalore", budget="medium")
    shortlist = [
        Restaurant(
            id="u1",
            name='Café "Roma" — 北京',
            location="Indiranagar, Bangalore",
            cuisines=["cafe"],
            cost_for_two=500,
            budget_band="low",
            rating=4.0,
            attributes=[],
        )
    ]
    messages = build_messages(prefs, shortlist)
    # Must remain valid-looking JSON fragment in the user message.
    assert "u1" in messages[1]["content"]
    assert "Café" in messages[1]["content"] or "Cafe" in messages[1]["content"]

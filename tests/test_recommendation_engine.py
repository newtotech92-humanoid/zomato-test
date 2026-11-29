"""Unit tests for recommend_with_llm orchestration (mocked Groq)."""

import pytest

from src.llm.client import LLMClient, LLMRequestError
from src.llm.engine import RecommendationEngine, recommend_with_llm
from src.models.preferences import UserPreferences
from src.models.restaurant import Restaurant


class FakeClient(LLMClient):
    def __init__(self, responses: list[str] | Exception) -> None:
        super().__init__(api_key="test", model="fake-model", client=object())
        self._responses = responses
        self.calls = 0

    def complete(self, messages):  # type: ignore[override]
        self.calls += 1
        if isinstance(self._responses, Exception):
            raise self._responses
        if not self._responses:
            raise LLMRequestError("No scripted responses left")
        return self._responses.pop(0)


def _prefs() -> UserPreferences:
    return UserPreferences(
        location="Bangalore",
        budget="medium",
        cuisine="Italian",
        min_rating=4.0,
        top_k=2,
    )


def _shortlist() -> list[Restaurant]:
    return [
        Restaurant(
            id="abc123",
            name="Pasta House",
            location="Indiranagar, Bangalore",
            cuisines=["italian"],
            cost_for_two=800,
            budget_band="medium",
            rating=4.5,
            attributes=["delivery"],
        ),
        Restaurant(
            id="def456",
            name="Roma Cafe",
            location="HSR, Bangalore",
            cuisines=["italian"],
            cost_for_two=700,
            budget_band="medium",
            rating=4.2,
            attributes=[],
        ),
    ]


VALID_JSON = """
{
  "summary": "Italian favorites",
  "recommendations": [
    {
      "id": "abc123",
      "name": "Pasta House",
      "rank": 1,
      "cuisine": "italian",
      "rating": 4.5,
      "estimated_cost": "medium",
      "explanation": "Best Italian match for Bangalore medium budget."
    }
  ]
}
"""


def test_recommend_with_llm_happy_path() -> None:
    client = FakeClient([VALID_JSON])
    engine = RecommendationEngine(client=client)
    result = recommend_with_llm(_prefs(), _shortlist(), engine=engine)
    assert not result.used_fallback
    assert result.recommendations[0].id == "abc123"
    assert client.calls == 1


def test_empty_shortlist_skips_llm() -> None:
    client = FakeClient(["should not be called"])
    engine = RecommendationEngine(client=client)
    result = engine.recommend(_prefs(), [])
    assert result.is_empty
    assert client.calls == 0
    assert result.message is not None


def test_parse_failure_retries_then_succeeds() -> None:
    client = FakeClient(["not-json", VALID_JSON])
    engine = RecommendationEngine(client=client, max_parse_attempts=2)
    result = engine.recommend(_prefs(), _shortlist())
    assert not result.used_fallback
    assert client.calls == 2
    assert result.recommendations[0].id == "abc123"


def test_parse_failure_uses_fallback_hook() -> None:
    client = FakeClient(["bad", "still-bad"])
    engine = RecommendationEngine(client=client, max_parse_attempts=2)
    result = engine.recommend(_prefs(), _shortlist())
    assert result.used_fallback
    assert client.calls == 2
    assert len(result.recommendations) == 2
    assert result.recommendations[0].id == "abc123"


def test_api_failure_uses_fallback() -> None:
    client = FakeClient(LLMRequestError("boom"))
    engine = RecommendationEngine(client=client, max_parse_attempts=2)
    result = engine.recommend(_prefs(), _shortlist())
    assert result.used_fallback
    assert "boom" in (result.message or "")


@pytest.mark.integration
def test_live_groq_optional() -> None:
    """Live Groq call — skipped unless RUN_LIVE_LLM=1 and API key is set."""
    import os

    if os.getenv("RUN_LIVE_LLM", "").strip() != "1":
        pytest.skip("Set RUN_LIVE_LLM=1 to enable live Groq integration test")

    from src.config import get_llm_api_key

    if not get_llm_api_key():
        pytest.skip("LLM_API_KEY / GROQ_API_KEY not configured")

    result = recommend_with_llm(_prefs(), _shortlist())
    assert not result.is_empty
    assert {r.id for r in result.recommendations}.issubset({"abc123", "def456"})

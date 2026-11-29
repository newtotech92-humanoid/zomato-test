"""Unit tests for LLM response parsing / grounding."""

import pytest

from src.llm.parser import ResponseParseError, ResponseParser
from src.models.restaurant import Restaurant


def _shortlist() -> list[Restaurant]:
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
            cuisines=["italian"],
            cost_for_two=700,
            budget_band="medium",
            rating=4.1,
            votes=40,
            attributes=[],
        ),
    ]


GOLDEN_JSON = """
{
  "summary": "Great Italian picks in Bangalore for a medium budget.",
  "recommendations": [
    {
      "id": "abc123",
      "name": "Wrong Name From Model",
      "rank": 1,
      "cuisine": "Italian",
      "rating": 9.9,
      "estimated_cost": "high",
      "explanation": "Strong Italian option near Indiranagar that fits a medium budget."
    },
    {
      "id": "def456",
      "name": "Roma Cafe",
      "rank": 2,
      "cuisine": "Italian",
      "rating": 4.1,
      "estimated_cost": "medium",
      "explanation": "Solid backup with good rating."
    }
  ]
}
"""


def test_parser_accepts_golden_json() -> None:
    result = ResponseParser().parse(GOLDEN_JSON, _shortlist(), top_k=5, model="test-model")
    assert result.summary.startswith("Great Italian")
    assert len(result.recommendations) == 2
    assert result.model == "test-model"
    # Catalog metadata wins over hallucinated fields.
    first = result.recommendations[0]
    assert first.id == "abc123"
    assert first.name == "Pasta House"
    assert first.rating == 4.5
    assert first.estimated_cost == "medium"
    assert first.rank == 1


def test_parser_rejects_invented_ids() -> None:
    raw = """
    {
      "summary": "Nope",
      "recommendations": [
        {
          "id": "not-in-shortlist",
          "name": "Fake Place",
          "rank": 1,
          "cuisine": "Italian",
          "rating": 5.0,
          "estimated_cost": "medium",
          "explanation": "Invented"
        }
      ]
    }
    """
    with pytest.raises(ResponseParseError, match="No recommendations matched"):
        ResponseParser().parse(raw, _shortlist(), top_k=5)


def test_parser_drops_unknown_keeps_valid() -> None:
    raw = """
    {
      "summary": "Mixed",
      "recommendations": [
        {
          "id": "ghost",
          "name": "Ghost",
          "rank": 1,
          "cuisine": "Italian",
          "rating": 5.0,
          "estimated_cost": "medium",
          "explanation": "Bad"
        },
        {
          "id": "def456",
          "name": "Roma Cafe",
          "rank": 2,
          "cuisine": "Italian",
          "rating": 4.1,
          "estimated_cost": "medium",
          "explanation": "Good"
        }
      ]
    }
    """
    result = ResponseParser().parse(raw, _shortlist(), top_k=5)
    assert [r.id for r in result.recommendations] == ["def456"]
    assert result.recommendations[0].rank == 1


def test_parser_enforces_top_k_and_dedupes() -> None:
    raw = """
    {
      "summary": "Dupes",
      "recommendations": [
        {"id": "abc123", "rank": 1, "explanation": "A"},
        {"id": "abc123", "rank": 2, "explanation": "A again"},
        {"id": "def456", "rank": 3, "explanation": "B"}
      ]
    }
    """
    result = ResponseParser().parse(raw, _shortlist(), top_k=1)
    assert len(result.recommendations) == 1
    assert result.recommendations[0].id == "abc123"


def test_parser_strips_markdown_fences() -> None:
    fenced = "```json\n" + GOLDEN_JSON + "\n```"
    result = ResponseParser().parse(fenced, _shortlist(), top_k=5)
    assert len(result.recommendations) == 2


def test_parser_rejects_invalid_json() -> None:
    with pytest.raises(ResponseParseError):
        ResponseParser().parse("not json at all", _shortlist(), top_k=5)

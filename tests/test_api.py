"""API tests with FastAPI TestClient (mocked LLM)."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.app import create_app
from src.llm.client import LLMClient, LLMRequestError
from src.llm.engine import RecommendationEngine
from src.models.recommendation import RecommendationItem, RecommendationResult


def _catalog() -> pd.DataFrame:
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
                "attributes": ["delivery"],
            },
            {
                "id": "r2",
                "name": "Budget Bites",
                "location": "BTM, Bangalore",
                "cuisines": ["north indian"],
                "cost_for_two": 300.0,
                "budget_band": "low",
                "rating": 4.0,
                "votes": 50,
                "attributes": ["delivery"],
            },
        ]
    )


class RecordingClient(LLMClient):
    def __init__(self) -> None:
        super().__init__(api_key="test", model="mock-groq", client=object())
        self.calls = 0

    def complete(self, messages):  # type: ignore[override]
        self.calls += 1
        return (
            '{"summary":"ok","recommendations":[{"id":"r1","name":"Pasta House",'
            '"rank":1,"cuisine":"italian","rating":4.5,"estimated_cost":"medium",'
            '"explanation":"Fits Bangalore medium Italian prefs."}]}'
        )


class FailingClient(LLMClient):
    def __init__(self) -> None:
        super().__init__(api_key="test", model="mock-groq", client=object())
        self.calls = 0

    def complete(self, messages):  # type: ignore[override]
        self.calls += 1
        raise LLMRequestError("upstream down")


@pytest.fixture
def mock_engine() -> RecommendationEngine:
    return RecommendationEngine(client=RecordingClient(), max_parse_attempts=1)


@pytest.fixture
def client(mock_engine: RecommendationEngine) -> TestClient:
    app = create_app(
        catalog=_catalog(),
        engine=mock_engine,
        load_catalog_on_startup=False,
    )
    with TestClient(app) as test_client:
        yield test_client


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["catalog_loaded"] is True
    assert payload["catalog_rows"] == 2


def test_recommend_validation_error(client: TestClient) -> None:
    response = client.post("/recommend", json={"location": "Bangalore"})
    assert response.status_code == 422


def test_recommend_happy_path_mocked_llm(
    client: TestClient,
    mock_engine: RecommendationEngine,
) -> None:
    response = client.post(
        "/recommend",
        json={
            "location": "Bangalore",
            "budget": "medium",
            "cuisine": "Italian",
            "min_rating": 4.0,
            "top_k": 3,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["request_id"]
    assert payload["candidate_count"] == 1
    assert payload["matched_count"] == 1
    assert payload["used_fallback"] is False
    assert payload["model"] == "mock-groq"
    assert len(payload["recommendations"]) == 1
    assert payload["recommendations"][0]["id"] == "r1"
    assert payload["recommendations"][0]["name"] == "Pasta House"
    assert mock_engine.client.calls == 1  # type: ignore[attr-defined]


def test_empty_shortlist_skips_llm(
    client: TestClient,
    mock_engine: RecommendationEngine,
) -> None:
    response = client.post(
        "/recommend",
        json={
            "location": "Atlantis",
            "budget": "medium",
            "cuisine": "Italian",
            "min_rating": 4.0,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["recommendations"] == []
    assert payload["candidate_count"] == 0
    assert payload["matched_count"] == 0
    assert payload["message"]
    assert "No restaurants matched" in payload["message"]
    assert mock_engine.client.calls == 0  # type: ignore[attr-defined]


def test_llm_failure_with_fallback_returns_200() -> None:
    engine = RecommendationEngine(
        client=FailingClient(),
        max_parse_attempts=1,
        enable_fallback=True,
    )
    app = create_app(catalog=_catalog(), engine=engine, load_catalog_on_startup=False)
    with TestClient(app) as client:
        response = client.post(
            "/recommend",
            json={"location": "Bangalore", "budget": "medium", "cuisine": "Italian"},
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["used_fallback"] is True
    assert len(payload["recommendations"]) >= 1


def test_llm_failure_without_fallback_returns_503() -> None:
    engine = RecommendationEngine(
        client=FailingClient(),
        max_parse_attempts=1,
        enable_fallback=False,
    )
    app = create_app(catalog=_catalog(), engine=engine, load_catalog_on_startup=False)
    with TestClient(app) as client:
        response = client.post(
            "/recommend",
            json={"location": "Bangalore", "budget": "medium", "cuisine": "Italian"},
        )
    assert response.status_code == 503
    assert "upstream" in response.json()["detail"].lower() or "failed" in response.json()["detail"].lower()


def test_catalog_loaded_once_not_per_request(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}
    frame = _catalog()

    def fake_get_catalog(*_args, **_kwargs):
        calls["n"] += 1
        return frame

    monkeypatch.setattr("src.app.get_catalog", fake_get_catalog)
    app = create_app(load_catalog_on_startup=True, engine=RecommendationEngine(client=RecordingClient()))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        client.post("/recommend", json={"location": "Bangalore", "budget": "low"})
        client.post("/recommend", json={"location": "Bangalore", "budget": "medium"})
    assert calls["n"] == 1


def test_meta_cuisines(client: TestClient) -> None:
    response = client.get("/meta/cuisines")
    assert response.status_code == 200
    items = response.json()["items"]
    assert "italian" in items
    assert "north indian" in items


def test_injectable_engine_dependency() -> None:
    """Ensure a custom engine on AppState is used (DI for mocking)."""

    class StubEngine(RecommendationEngine):
        def __init__(self) -> None:
            super().__init__(client=RecordingClient())

        def recommend(self, prefs, shortlist):  # type: ignore[override]
            restaurant = shortlist[0]
            return RecommendationResult(
                summary="stubbed",
                recommendations=[
                    RecommendationItem(
                        id=restaurant.id,
                        name=restaurant.name,
                        rank=1,
                        cuisine="italian",
                        rating=restaurant.rating,
                        estimated_cost="medium",
                        explanation="from stub engine",
                        restaurant=restaurant,
                    )
                ],
                model="stub-model",
                used_fallback=False,
            )

    stub = StubEngine()
    app = create_app(catalog=_catalog(), engine=stub, load_catalog_on_startup=False)
    with TestClient(app) as client:
        response = client.post(
            "/recommend",
            json={"location": "Bangalore", "budget": "medium", "cuisine": "Italian"},
        )
    assert response.status_code == 200
    assert response.json()["summary"] == "stubbed"
    assert response.json()["model"] == "stub-model"
    assert response.json()["recommendations"][0]["explanation"] == "from stub engine"

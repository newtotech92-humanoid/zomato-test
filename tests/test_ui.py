"""Smoke tests for the Phase 5 web UI."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.app import create_app
from src.llm.client import LLMClient
from src.llm.engine import RecommendationEngine
from src.ui import INDEX_HTML, STATIC_DIR


class RecordingClient(LLMClient):
    def __init__(self) -> None:
        super().__init__(api_key="test", model="mock-groq", client=object())
        self.calls = 0

    def complete(self, messages):  # type: ignore[override]
        self.calls += 1
        return (
            '{"summary":"UI smoke picks","recommendations":[{"id":"r1","name":"Pasta House",'
            '"rank":1,"cuisine":"italian","rating":4.5,"estimated_cost":"medium",'
            '"explanation":"Great Italian match."}]}'
        )


def _catalog() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": "r1",
                "name": "Pasta House",
                "location": "Indiranagar, Bangalore",
                "cuisines": ["italian"],
                "cost_for_two": 800.0,
                "budget_band": "medium",
                "rating": 4.5,
                "votes": 100,
                "attributes": ["delivery"],
            }
        ]
    )


@pytest.fixture
def client() -> TestClient:
    app = create_app(
        catalog=_catalog(),
        engine=RecommendationEngine(client=RecordingClient(), max_parse_attempts=1),
        load_catalog_on_startup=False,
    )
    with TestClient(app) as test_client:
        yield test_client


def test_static_assets_exist() -> None:
    assert INDEX_HTML.is_file()
    assert (STATIC_DIR / "styles.css").is_file()
    assert (STATIC_DIR / "app.js").is_file()


def test_ui_home_serves_form(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert "Platewise" in html
    assert 'id="prefs-form"' in html
    assert 'id="location"' in html
    assert 'id="cuisine"' in html
    assert "<select" in html
    assert 'name="budget"' in html
    assert 'name="min_rating"' in html
    assert 'name="tags"' in html
    assert 'name="top_k"' in html
    assert 'id="view-loading"' in html
    assert 'id="view-results"' in html
    assert "hidden" in html


def test_static_css_and_js(client: TestClient) -> None:
    css = client.get("/static/styles.css")
    js = client.get("/static/app.js")
    assert css.status_code == 200
    assert "Newsreader" in css.text or "--primary" in css.text
    assert js.status_code == 200
    assert "/recommend" in js.text


def test_ui_and_api_same_origin_recommend(client: TestClient) -> None:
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
    assert payload["recommendations"][0]["name"] == "Pasta House"

"""Meta endpoint tests for locality/cuisine dropdowns."""

import pandas as pd
from fastapi.testclient import TestClient

from src.app import create_app
from src.llm.client import LLMClient
from src.llm.engine import RecommendationEngine


class DummyClient(LLMClient):
    def __init__(self) -> None:
        super().__init__(api_key="test", model="mock", client=object())

    def complete(self, messages):  # type: ignore[override]
        return '{"summary":"x","recommendations":[]}'


def test_meta_locations_are_localities_only() -> None:
    catalog = pd.DataFrame(
        [
            {
                "id": "1",
                "name": "A",
                "location": "Indiranagar, Bangalore",
                "cuisines": ["italian"],
                "cost_for_two": 800,
                "budget_band": "medium",
                "rating": 4.5,
                "votes": 10,
                "attributes": [],
            },
            {
                "id": "2",
                "name": "B",
                "location": "BTM, Bangalore",
                "cuisines": ["chinese"],
                "cost_for_two": 400,
                "budget_band": "low",
                "rating": 4.0,
                "votes": 5,
                "attributes": [],
            },
        ]
    )
    app = create_app(
        catalog=catalog,
        engine=RecommendationEngine(client=DummyClient()),
        load_catalog_on_startup=False,
    )
    with TestClient(app) as client:
        response = client.get("/meta/locations")
        cuisines = client.get("/meta/cuisines")

    assert response.status_code == 200
    items = response.json()["items"]
    assert items == ["BTM", "Indiranagar"]
    assert "Bangalore" not in items
    assert "Bengaluru" not in items

    assert cuisines.status_code == 200
    assert set(cuisines.json()["items"]) == {"chinese", "italian"}

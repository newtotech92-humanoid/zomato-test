"""CLI: filter catalog by sample preferences and print the shortlist.

Usage:
    python -m src.filtering
    python -m src.filtering --location Bangalore --budget medium --cuisine Italian --min-rating 4.0
"""

from __future__ import annotations

import argparse
import json

from src.filtering.filter_service import filter_restaurants
from src.models.preferences import UserPreferences


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Filter restaurants by preferences.")
    parser.add_argument("--location", default="Bangalore")
    parser.add_argument(
        "--budget",
        default="medium",
        choices=["low", "medium", "high"],
    )
    parser.add_argument("--cuisine", default="Italian")
    parser.add_argument("--min-rating", type=float, default=4.0)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument(
        "--extras",
        nargs="*",
        default=[],
        help="Optional soft preference tags (e.g. delivery book_table).",
    )
    args = parser.parse_args(argv)

    prefs = UserPreferences(
        location=args.location,
        budget=args.budget,
        cuisine=args.cuisine,
        min_rating=args.min_rating,
        extras=args.extras,
        top_k=args.top_k,
    )
    result = filter_restaurants(prefs)

    print(
        f"Preferences: location={prefs.location}, budget={prefs.budget.value}, "
        f"cuisine={prefs.cuisine}, min_rating={prefs.min_rating}, top_k={prefs.top_k}"
    )
    print(f"Matched before truncation: {result.matched_count}")
    print(f"Shortlist size: {len(result.restaurants)} (limit={result.candidate_limit})")

    if result.message:
        print(result.message)
        return

    for rank, restaurant in enumerate(result.restaurants, start=1):
        payload = restaurant.model_dump()
        payload["rank"] = rank
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        print("---")


if __name__ == "__main__":
    main()

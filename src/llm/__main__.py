"""CLI dry-run: filter → Groq rank/explain → print recommendations.

Usage:
    python -m src.llm
    python -m src.llm --location Bangalore --budget medium --cuisine Italian --min-rating 4.0
"""

from __future__ import annotations

import argparse
import json
import sys

from src.filtering.filter_service import filter_restaurants
from src.llm.engine import recommend_with_llm
from src.models.preferences import UserPreferences


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Dry-run Groq ranking over a filtered shortlist."
    )
    parser.add_argument("--location", default="Bangalore")
    parser.add_argument(
        "--budget",
        default="medium",
        choices=["low", "medium", "high"],
    )
    parser.add_argument("--cuisine", default="Italian")
    parser.add_argument("--min-rating", type=float, default=4.0)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument(
        "--extras",
        nargs="*",
        default=[],
        help="Optional soft preference tags.",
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
    filtered = filter_restaurants(prefs)
    print(
        f"Filter: matched={filtered.matched_count} "
        f"shortlist={len(filtered.restaurants)} limit={filtered.candidate_limit}"
    )
    if filtered.is_empty:
        print(filtered.message or "No matches.")
        return 0

    result = recommend_with_llm(prefs, filtered.restaurants)
    print(f"Model: {result.model}")
    print(f"Fallback: {result.used_fallback}")
    if result.message:
        print(f"Note: {result.message}")
    print(f"Summary: {result.summary}")
    print("---")
    for item in result.recommendations:
        payload = item.model_dump(exclude={"restaurant"})
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        print("---")
    return 0


if __name__ == "__main__":
    sys.exit(main())

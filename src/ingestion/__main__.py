"""CLI: load the catalog and print sample restaurants.

Usage:
    python -m src.ingestion
    python -m src.ingestion --refresh
    python -m src.ingestion --n 10
"""

from __future__ import annotations

import argparse
import json

from src.ingestion.load_dataset import get_catalog


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Load restaurant catalog and print samples.")
    parser.add_argument(
        "-n",
        type=int,
        default=5,
        help="Number of sample restaurants to print (default: 5).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Force rebuild from Hugging Face (ignore local cache).",
    )
    args = parser.parse_args(argv)

    catalog = get_catalog(force_refresh=args.refresh)
    print(f"Catalog rows: {len(catalog)}")
    print(f"Columns: {list(catalog.columns)}")
    print()

    sample = catalog.head(args.n)
    for _, row in sample.iterrows():
        payload = {
            "id": row["id"],
            "name": row["name"],
            "location": row["location"],
            "cuisines": row["cuisines"],
            "cost_for_two": row["cost_for_two"],
            "budget_band": row["budget_band"],
            "rating": row["rating"],
            "votes": row["votes"],
            "attributes": row["attributes"],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        print("---")


if __name__ == "__main__":
    main()

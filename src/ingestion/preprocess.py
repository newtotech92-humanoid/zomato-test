"""Clean and normalize raw Zomato rows into the canonical restaurant schema."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import pandas as pd

from src.ingestion.constants import (
    BUDGET_LOW_MAX,
    BUDGET_MEDIUM_MAX,
    CANONICAL_COLUMNS,
    CITY_ALIASES,
    CUISINE_ALIASES,
    DEFAULT_CITY,
)

_COST_RE = re.compile(r"(\d+(?:\.\d+)?)")
_RATING_RE = re.compile(r"(\d+(?:\.\d+)?)")


def parse_rating(value: Any) -> float | None:
    """Parse Zomato-style ratings like ``4.1/5``, ``NEW``, ``-`` into a float."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        rating = float(value)
        return rating if 0.0 <= rating <= 5.0 else None

    text = str(value).strip()
    if not text or text.upper() in {"NEW", "-", "NAN", "NONE"}:
        return None

    match = _RATING_RE.search(text.replace(" ", ""))
    if not match:
        return None
    rating = float(match.group(1))
    if rating > 5.0 and "/" in text:
        # Already handled by regex on "4.1/5"; keep for safety.
        rating = float(text.split("/")[0].strip())
    if not 0.0 <= rating <= 5.0:
        return None
    return rating


def parse_cost(value: Any) -> float | None:
    """Parse cost-for-two values, including comma/currency noise."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        cost = float(value)
        return cost if cost >= 0 else None

    text = str(value).strip()
    if not text or text.upper() in {"NAN", "NONE", "-"}:
        return None

    cleaned = text.replace(",", "").replace("₹", "").replace("Rs.", "").replace("Rs", "")
    match = _COST_RE.search(cleaned)
    if not match:
        return None
    cost = float(match.group(1))
    return cost if cost >= 0 else None


def normalize_cuisine_token(token: str) -> str:
    """Lowercase, trim, and apply alias map for a single cuisine tag."""
    cleaned = " ".join(token.strip().lower().split())
    if not cleaned:
        return ""
    return CUISINE_ALIASES.get(cleaned, cleaned)


def normalize_cuisines(value: Any) -> list[str]:
    """Split a cuisine string into a deduplicated list of normalized tags."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    if isinstance(value, list):
        parts = value
    else:
        parts = str(value).split(",")

    seen: set[str] = set()
    result: list[str] = []
    for part in parts:
        tag = normalize_cuisine_token(str(part))
        if tag and tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def derive_budget_band(cost: float | None) -> str | None:
    """
    Map numeric cost-for-two (INR) to ``low`` / ``medium`` / ``high``.

    Thresholds (inclusive upper bounds):
    - low:    cost <= {low}
    - medium: {low} < cost <= {medium}
    - high:   cost > {medium}

    Returns ``None`` when cost is missing/unparseable.
    """.format(low=BUDGET_LOW_MAX, medium=BUDGET_MEDIUM_MAX)
    if cost is None or (isinstance(cost, float) and pd.isna(cost)):
        return None
    if cost < 0:
        return None
    if cost <= BUDGET_LOW_MAX:
        return "low"
    if cost <= BUDGET_MEDIUM_MAX:
        return "medium"
    return "high"


def _normalize_city_token(token: str) -> str:
    key = " ".join(token.strip().lower().split())
    return CITY_ALIASES.get(key, token.strip())


def normalize_location(locality: Any, address: Any = None) -> str | None:
    """
    Build a searchable location string.

    Dataset localities are Bangalore neighborhoods (e.g. ``BTM``). We append
    the city when missing so prefs like ``Bangalore`` can match later.
    """
    if locality is None or (isinstance(locality, float) and pd.isna(locality)):
        return None
    text = " ".join(str(locality).strip().split())
    if not text:
        return None

    lower = text.lower()
    if any(alias in lower for alias in CITY_ALIASES):
        return text

    city = DEFAULT_CITY
    if address is not None and not (isinstance(address, float) and pd.isna(address)):
        address_lower = str(address).lower()
        for alias, canonical in CITY_ALIASES.items():
            if alias in address_lower:
                city = canonical
                break

    return f"{text}, {city}"


def build_attributes(row: dict[str, Any]) -> list[str]:
    """Derive soft-match tags from boolean/categorical source fields."""
    tags: list[str] = []

    online = str(row.get("online_order", "")).strip().lower()
    if online == "yes":
        tags.append("online_order")
        tags.append("delivery")

    book = str(row.get("book_table", "")).strip().lower()
    if book == "yes":
        tags.append("book_table")
        tags.append("reservations")

    for field in ("rest_type", "listed_in(type)"):
        raw = row.get(field)
        if raw is None or (isinstance(raw, float) and pd.isna(raw)):
            continue
        for part in str(raw).split(","):
            tag = " ".join(part.strip().lower().split())
            if tag and tag not in tags:
                tags.append(tag)

    tags.append(f"city:{DEFAULT_CITY.lower()}")
    return tags


def _stable_id(name: str, location: str, address: Any) -> str:
    addr = "" if address is None or (isinstance(address, float) and pd.isna(address)) else str(address)
    payload = f"{name}|{location}|{addr}".encode("utf-8")
    return hashlib.sha1(payload).hexdigest()[:16]


def _parse_votes(value: Any) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        votes = int(float(str(value).replace(",", "").strip()))
    except (TypeError, ValueError):
        return None
    return votes if votes >= 0 else None


def locality_label(location: str) -> str:
    """Strip trailing city suffix for UI locality lists (e.g. within Bangalore)."""
    text = " ".join(str(location).strip().split())
    lower = text.lower()
    for alias in sorted(CITY_ALIASES.keys(), key=len, reverse=True):
        suffix = f", {alias}"
        if lower.endswith(suffix):
            return text[: -len(suffix)].strip()
        if lower == alias:
            return ""
    # Also handle canonical city casing already applied.
    for canonical in sorted(set(CITY_ALIASES.values()), key=len, reverse=True):
        suffix = f", {canonical}"
        if text.endswith(suffix):
            return text[: -len(suffix)].strip()
        if text.lower() == canonical.lower():
            return ""
    return text


def preprocess_dataframe(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Map raw Hugging Face columns onto the canonical restaurant schema.

    Drops rows missing name or location. Keeps unrated / ``NEW`` rows with
    ``rating=None`` so the full usable catalog is retained. Deduplicates by
    ``(name, location)`` keeping the highest-voted (then highest-rated) row.
    """
    if raw.empty:
        raise RuntimeError("Raw dataset is empty; cannot build restaurant catalog.")

    records: list[dict[str, Any]] = []
    for row in raw.to_dict(orient="records"):
        name = row.get("name")
        if name is None or (isinstance(name, float) and pd.isna(name)):
            continue
        name_text = " ".join(str(name).strip().split())
        if not name_text:
            continue

        location = normalize_location(row.get("location"), row.get("address"))
        if not location:
            continue

        # Keep unrated restaurants; filters enforce min_rating at query time.
        rating = parse_rating(row.get("rate"))

        cost = parse_cost(row.get("approx_cost(for two people)"))
        votes = _parse_votes(row.get("votes"))

        records.append(
            {
                "id": _stable_id(name_text, location, row.get("address")),
                "name": name_text,
                "location": location,
                "cuisines": normalize_cuisines(row.get("cuisines")),
                "cost_for_two": cost,
                "budget_band": derive_budget_band(cost),
                "rating": rating,
                "votes": votes,
                "attributes": build_attributes(row),
            }
        )

    if not records:
        raise RuntimeError("All rows were dropped during preprocessing; catalog is empty.")

    df = pd.DataFrame.from_records(records)
    df = df.sort_values(
        by=["votes", "rating"],
        ascending=[False, False],
        na_position="last",
    )
    df = df.drop_duplicates(subset=["name", "location"], keep="first")
    df = df.drop_duplicates(subset=["id"], keep="first")
    df = df.reset_index(drop=True)

    # Ensure column order matches the canonical schema.
    return df[CANONICAL_COLUMNS]


def serialize_catalog_for_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """Convert list columns to JSON strings for portable Parquet storage."""
    out = df.copy()
    out["cuisines"] = out["cuisines"].map(lambda v: json.dumps(v, ensure_ascii=False))
    out["attributes"] = out["attributes"].map(lambda v: json.dumps(v, ensure_ascii=False))
    return out


def deserialize_catalog_from_parquet(df: pd.DataFrame) -> pd.DataFrame:
    """Restore list columns after reading Parquet cache."""
    out = df.copy()
    out["cuisines"] = out["cuisines"].map(
        lambda v: json.loads(v) if isinstance(v, str) else (v or [])
    )
    out["attributes"] = out["attributes"].map(
        lambda v: json.loads(v) if isinstance(v, str) else (v or [])
    )
    if "schema_version" in out.columns:
        out = out.drop(columns=["schema_version"])
    return out[CANONICAL_COLUMNS]

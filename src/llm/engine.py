"""Orchestrate prompt → Groq → parse (with one retry + fallback hook)."""

from __future__ import annotations

import logging
from typing import Callable

from src.llm.client import LLMClient, LLMConfigError, LLMRequestError
from src.llm.parser import ResponseParseError, ResponseParser
from src.llm.prompt_builder import PromptBuilder
from src.models.preferences import UserPreferences
from src.models.recommendation import RecommendationItem, RecommendationResult
from src.models.restaurant import Restaurant

logger = logging.getLogger(__name__)

FallbackFn = Callable[
    [UserPreferences, list[Restaurant], str | None],
    RecommendationResult,
]


def deterministic_fallback(
    prefs: UserPreferences,
    shortlist: list[Restaurant],
    reason: str | None = None,
) -> RecommendationResult:
    """
    Filter-ranked top-K with generic explanations.

    Prepared for Phase 6 hardening; used when Groq output cannot be parsed
    after one retry (or the API call fails).
    """
    top_k = prefs.top_k or 5
    items: list[RecommendationItem] = []
    for index, restaurant in enumerate(shortlist[:top_k], start=1):
        cuisine = restaurant.cuisines[0] if restaurant.cuisines else "unknown"
        items.append(
            RecommendationItem(
                id=restaurant.id,
                name=restaurant.name,
                rank=index,
                cuisine=cuisine,
                rating=restaurant.rating,
                estimated_cost=restaurant.budget_band or "unknown",
                explanation=(
                    f"{restaurant.name} is a strong filter match for "
                    f"{prefs.location} ({prefs.budget.value} budget"
                    f"{f', {prefs.cuisine}' if prefs.cuisine else ''}). "
                    "AI explanation unavailable; ranked by rating/cost fit."
                ),
                restaurant=restaurant,
            )
        )

    note = reason or "LLM unavailable; returned filter-ranked results."
    summary = (
        f"Showing {len(items)} filter-ranked restaurants for {prefs.location}. "
        f"({note})"
    )
    return RecommendationResult(
        summary=summary,
        recommendations=items,
        model=None,
        used_fallback=True,
        message=note,
    )


class RecommendationEngine:
    """Rank a shortlist via Groq and return grounded recommendations."""

    def __init__(
        self,
        *,
        client: LLMClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        parser: ResponseParser | None = None,
        fallback_fn: FallbackFn | None = None,
        max_parse_attempts: int = 2,
        enable_fallback: bool = True,
    ) -> None:
        self.client = client or LLMClient()
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.parser = parser or ResponseParser()
        self.fallback_fn = fallback_fn or deterministic_fallback
        self.max_parse_attempts = max(1, max_parse_attempts)
        self.enable_fallback = enable_fallback

    def recommend(
        self,
        prefs: UserPreferences,
        shortlist: list[Restaurant],
    ) -> RecommendationResult:
        if not shortlist:
            return RecommendationResult(
                summary="",
                recommendations=[],
                model=self.client.model,
                used_fallback=False,
                message="No candidates to rank; skipped LLM call.",
            )

        messages = self.prompt_builder.build(prefs, shortlist, top_k=prefs.top_k)
        top_k = prefs.top_k or 5
        last_error: Exception | None = None

        for attempt in range(1, self.max_parse_attempts + 1):
            try:
                raw = self.client.complete(messages)
                return self.parser.parse(
                    raw,
                    shortlist,
                    top_k=top_k,
                    model=self.client.model,
                )
            except (ResponseParseError, LLMRequestError, LLMConfigError) as exc:
                last_error = exc
                logger.warning(
                    "LLM recommend attempt %s/%s failed: %s",
                    attempt,
                    self.max_parse_attempts,
                    exc,
                )
                if attempt >= self.max_parse_attempts:
                    break
                # Nudge the model on retry after parse failures.
                if isinstance(exc, ResponseParseError):
                    messages = [
                        *messages,
                        {
                            "role": "user",
                            "content": (
                                "Your previous reply was invalid. "
                                "Return ONLY valid JSON matching the required schema, "
                                "using candidate ids from the list."
                            ),
                        },
                    ]

        reason = f"LLM failed after retries: {last_error}"
        if not self.enable_fallback:
            raise LLMRequestError(reason) from last_error
        return self.fallback_fn(prefs, shortlist, reason)


def recommend_with_llm(
    prefs: UserPreferences,
    shortlist: list[Restaurant],
    *,
    engine: RecommendationEngine | None = None,
) -> RecommendationResult:
    """Public Phase 3 deliverable: ``recommend_with_llm(prefs, shortlist)``."""
    return (engine or RecommendationEngine()).recommend(prefs, shortlist)

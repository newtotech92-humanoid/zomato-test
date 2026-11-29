"""LLM prompt building, Groq client, and response parsing."""

from src.llm.client import LLMClient, LLMConfigError, LLMRequestError
from src.llm.engine import (
    RecommendationEngine,
    deterministic_fallback,
    recommend_with_llm,
)
from src.llm.parser import ResponseParseError, ResponseParser
from src.llm.prompt_builder import PromptBuilder, build_messages

__all__ = [
    "LLMClient",
    "LLMConfigError",
    "LLMRequestError",
    "PromptBuilder",
    "RecommendationEngine",
    "ResponseParseError",
    "ResponseParser",
    "build_messages",
    "deterministic_fallback",
    "recommend_with_llm",
]

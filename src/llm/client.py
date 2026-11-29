"""Groq LLM client for chat completions."""

from __future__ import annotations

import logging
from typing import Any

from src.config import (
    get_llm_api_key,
    get_llm_model,
    get_llm_temperature,
    get_llm_timeout_seconds,
)

logger = logging.getLogger(__name__)


class LLMConfigError(RuntimeError):
    """Raised when Groq credentials / model config are missing or invalid."""


class LLMRequestError(RuntimeError):
    """Raised when the Groq API call fails (timeout, auth, upstream)."""


class LLMClient:
    """Thin Groq chat wrapper with timeout and configurable model."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
        timeout_seconds: float | None = None,
        client: Any | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else get_llm_api_key()
        self.model = model or get_llm_model()
        self.temperature = (
            temperature if temperature is not None else get_llm_temperature()
        )
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else get_llm_timeout_seconds()
        )
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.api_key:
            raise LLMConfigError(
                "Missing Groq API key. Set LLM_API_KEY or GROQ_API_KEY in your .env file."
            )
        try:
            from groq import Groq
        except ImportError as exc:  # pragma: no cover
            raise LLMConfigError(
                "The `groq` package is required. Install with: pip install -r requirements.txt"
            ) from exc

        self._client = Groq(api_key=self.api_key, timeout=self.timeout_seconds)
        return self._client

    def complete(self, messages: list[dict[str, str]]) -> str:
        """
        Call Groq chat completions and return the assistant text content.

        Never logs the API key or full secrets.
        """
        client = self._get_client()
        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                response_format={"type": "json_object"},
            )
        except LLMConfigError:
            raise
        except Exception as exc:  # noqa: BLE001 — normalize provider errors
            message = str(exc)
            lowered = message.lower()
            if "api key" in lowered or "401" in lowered or "unauthorized" in lowered:
                raise LLMRequestError(
                    "Groq authentication failed. Check LLM_API_KEY / GROQ_API_KEY."
                ) from exc
            if "timeout" in lowered or "timed out" in lowered:
                raise LLMRequestError(
                    f"Groq request timed out after {self.timeout_seconds}s."
                ) from exc
            raise LLMRequestError(f"Groq request failed: {exc}") from exc

        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise LLMRequestError("Groq returned an empty or malformed response.") from exc

        if content is None or not str(content).strip():
            raise LLMRequestError("Groq returned an empty response body.")

        text = str(content).strip()
        logger.info(
            "Groq completion ok model=%s chars=%s",
            self.model,
            len(text),
        )
        return text

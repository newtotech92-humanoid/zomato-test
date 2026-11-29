"""Environment-backed runtime configuration."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

_DEFAULT_CANDIDATE_LIMIT = 20
_DEFAULT_TOP_K = 5
_MAX_TOP_K = 10
_DEFAULT_LLM_MODEL = "openai/gpt-oss-20b"
_DEFAULT_LLM_TEMPERATURE = 0.3
_DEFAULT_LLM_TIMEOUT_SECONDS = 45.0


def _load_env() -> None:
    # Prefer project-root .env regardless of process cwd.
    project_root = Path(__file__).resolve().parents[1]
    load_dotenv(project_root / ".env")
    load_dotenv()  # also allow cwd overrides


def get_candidate_limit() -> int:
    """Max restaurants passed to the LLM shortlist stage."""
    _load_env()
    raw = os.getenv("CANDIDATE_LIMIT", str(_DEFAULT_CANDIDATE_LIMIT))
    try:
        value = int(raw)
    except ValueError:
        return _DEFAULT_CANDIDATE_LIMIT
    return max(1, value)


def get_default_top_k() -> int:
    """Default number of recommendations to return to the user."""
    _load_env()
    raw = os.getenv("DEFAULT_TOP_K", str(_DEFAULT_TOP_K))
    try:
        value = int(raw)
    except ValueError:
        return _DEFAULT_TOP_K
    return min(_MAX_TOP_K, max(1, value))


def get_max_top_k() -> int:
    return _MAX_TOP_K


def get_llm_api_key() -> str | None:
    """
    Groq API key.

    Accepts ``LLM_API_KEY`` (project convention) or ``GROQ_API_KEY`` (Groq SDK default).
    """
    _load_env()
    for name in ("LLM_API_KEY", "GROQ_API_KEY"):
        value = os.getenv(name, "").strip()
        if value and value.lower() not in {"your_api_key_here", "changeme"}:
            return value
    return None


def get_llm_model() -> str:
    _load_env()
    return os.getenv("LLM_MODEL", _DEFAULT_LLM_MODEL).strip() or _DEFAULT_LLM_MODEL


def get_llm_temperature() -> float:
    _load_env()
    raw = os.getenv("LLM_TEMPERATURE", str(_DEFAULT_LLM_TEMPERATURE))
    try:
        return float(raw)
    except ValueError:
        return _DEFAULT_LLM_TEMPERATURE


def get_llm_timeout_seconds() -> float:
    _load_env()
    raw = os.getenv("LLM_TIMEOUT_SECONDS", str(_DEFAULT_LLM_TIMEOUT_SECONDS))
    try:
        return max(1.0, float(raw))
    except ValueError:
        return _DEFAULT_LLM_TIMEOUT_SECONDS


def get_cors_origins() -> list[str]:
    """
    Allowed browser origins for CORS (comma-separated ``CORS_ORIGINS``).

    Defaults to the Vite dev server so local ``npm run dev`` works against the API.
    Use ``*`` only for a temporary smoke test; prefer exact Vercel URLs in production.
    """
    _load_env()
    raw = os.getenv("CORS_ORIGINS", "http://localhost:5173").strip()
    if not raw:
        return ["http://localhost:5173"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]

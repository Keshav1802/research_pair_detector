"""Configuration and .env loading utilities for LLM API providers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROVIDER_DEFAULTS: dict[str, tuple[str, str, str]] = {
    # provider -> (env_key_name, default_base_url, default_model)
    "gemini": (
        "GEMINI_API_KEY",
        "https://generativelanguage.googleapis.com/v1beta",
        "gemini-3.5-flash-lite",
    ),
    "openai": (
        "OPENAI_API_KEY",
        "https://api.openai.com/v1",
        "gpt-4o-mini",
    ),
    "groq": (
        "GROQ_API_KEY",
        "https://api.groq.com/openai/v1",
        "llama-3.3-70b-versatile",
    ),
    "openrouter": (
        "OPENROUTER_API_KEY",
        "https://openrouter.ai/api/v1",
        "meta-llama/llama-3.3-70b-instruct:free",
    ),
}


@dataclass(frozen=True)
class LLMConfig:
    """Resolved LLM provider configuration."""

    provider: str
    api_key: str
    base_url: str
    model: str
    temperature: float = 0.0
    max_tokens: int = 1024
    timeout: int = 90


def load_dotenv_file(env_path: Path = Path(".env")) -> dict[str, str]:
    """Parse key=value pairs from a local .env file without overwriting process env."""
    loaded: dict[str, str] = {}
    if not env_path.exists():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
        loaded[key] = value
    return loaded


def _detect_provider() -> str:
    explicit = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if explicit:
        return explicit
    for provider, (env_key, _, _) in PROVIDER_DEFAULTS.items():
        if os.environ.get(env_key, "").strip():
            return provider
    if os.environ.get("LLM_BASE_URL", "").strip():
        return "openai_compatible"
    raise ValueError(
        "No LLM provider configured. Copy .env.example to .env and set "
        "LLM_PROVIDER plus an API key (e.g., GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY)."
    )


def resolve_llm_config(
    env_path: Path = Path(".env"),
    provider_override: str | None = None,
    model_override: str | None = None,
) -> LLMConfig:
    """Load .env and resolve provider, endpoint, API key, and model settings."""
    load_dotenv_file(env_path)
    provider = (provider_override or _detect_provider()).strip().lower()

    temperature = float(os.environ.get("LLM_TEMPERATURE", "0.0"))
    max_tokens = int(os.environ.get("LLM_MAX_TOKENS", "1024"))

    if provider in PROVIDER_DEFAULTS:
        env_key, default_url, default_model = PROVIDER_DEFAULTS[provider]
        api_key = (
            os.environ.get("LLM_API_KEY", "").strip()
            or os.environ.get(env_key, "").strip()
        )
        if not api_key or api_key.startswith("your_"):
            raise ValueError(f"Missing valid API key in environment variable {env_key} (or LLM_API_KEY).")
        base_url = os.environ.get("LLM_BASE_URL", "").strip() or default_url
        model = (model_override or os.environ.get("LLM_MODEL", "").strip() or default_model)
        return LLMConfig(
            provider=provider,
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    if provider == "openai_compatible":
        api_key = os.environ.get("LLM_API_KEY", "").strip()
        base_url = os.environ.get("LLM_BASE_URL", "").strip()
        model = (model_override or os.environ.get("LLM_MODEL", "").strip())
        if not base_url or not model or not api_key:
            raise ValueError(
                "openai_compatible provider requires LLM_BASE_URL, LLM_API_KEY, and LLM_MODEL."
            )
        return LLMConfig(
            provider=provider,
            api_key=api_key,
            base_url=base_url.rstrip("/"),
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    raise ValueError(
        f"Unsupported LLM_PROVIDER={provider!r}. Expected one of: "
        f"{', '.join([*PROVIDER_DEFAULTS.keys(), 'openai_compatible'])}."
    )

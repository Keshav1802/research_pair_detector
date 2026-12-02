"""HTTP client and JSON normalization utilities for supported LLM APIs."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import requests

from src.config import LLMConfig
from src.prompts import CONFLICT_CATEGORIES


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from raw model output, stripping code fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object, got {type(parsed).__name__}")
    return parsed


def normalize_conflict_prediction(parsed: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize required assignment fields from model JSON output."""
    claim = str(parsed.get("conflicting_claim", "")).strip()
    raw_type = str(parsed.get("conflict_type", "")).strip().lower().replace(" ", "_").replace("-", "_")
    explanation = str(parsed.get("explanation", "")).strip()

    normalized: dict[str, Any] = {
        "conflicting_claim": claim,
        "conflict_type": raw_type,
        "explanation": explanation,
        "is_valid_conflict_type": raw_type in CONFLICT_CATEGORIES,
    }
    for extra_key in ("shared_question", "paper_a_position", "paper_b_position", "divergence_reason"):
        if extra_key in parsed:
            normalized[extra_key] = str(parsed[extra_key]).strip()
    return normalized


def _parse_retry_delay_seconds(response: requests.Response | None, default_delay: float) -> float:
    """Extract provider-suggested backoff seconds from Retry-After header or JSON error body."""
    if response is None:
        return default_delay
    header_val = response.headers.get("Retry-After")
    if header_val:
        try:
            return min(max(float(header_val), default_delay), 65.0)
        except ValueError:
            pass
    try:
        body = response.json()
    except ValueError:
        return default_delay
    for detail in body.get("error", {}).get("details", []):
        delay_str = str(detail.get("retryDelay", ""))
        match = re.match(r"^(\d+(?:\.\d+)?)s$", delay_str.strip())
        if match:
            return min(max(float(match.group(1)) + 2.0, default_delay), 65.0)
    return default_delay


class LLMClient:
    """Thin multi-provider HTTP client for Gemini and OpenAI-compatible APIs."""

    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    def complete_json(self, system_prompt: str, user_prompt: str, max_retries: int = 4) -> dict[str, Any]:
        """Send prompts to the configured LLM and return parsed output plus usage metadata."""
        last_error: Exception | None = None
        for attempt in range(max_retries):
            try:
                started = time.perf_counter()
                if self.config.provider == "gemini":
                    raw_text, usage = self._call_gemini(system_prompt, user_prompt)
                else:
                    raw_text, usage = self._call_openai_compatible(system_prompt, user_prompt)
                latency_sec = round(time.perf_counter() - started, 3)

                parsed = extract_json_object(raw_text)
                normalized = normalize_conflict_prediction(parsed)
                return {
                    "prediction": normalized,
                    "raw_text": raw_text,
                    "usage": usage,
                    "latency_sec": latency_sec,
                }
            except requests.HTTPError as exc:
                last_error = exc
                status = exc.response.status_code if exc.response is not None else None
                if status in {429, 500, 502, 503, 504} and attempt < max_retries - 1:
                    wait_sec = 2.0 * (attempt + 1)
                    if status == 429:
                        wait_sec = _parse_retry_delay_seconds(exc.response, default_delay=15.0 * (attempt + 1))
                    time.sleep(wait_sec)
                    continue
                raise
            except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt < max_retries - 1:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise

        assert last_error is not None
        raise last_error

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, Any]]:
        url = f"{self.config.base_url}/models/{self.config.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": self.config.temperature,
                "maxOutputTokens": max(self.config.max_tokens, 4096),
                "responseMimeType": "application/json",
            },
        }
        response = requests.post(
            url,
            headers={"x-goog-api-key": self.config.api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=self.config.timeout,
        )
        if response.status_code >= 400:
            raise requests.HTTPError(
                f"Gemini API error {response.status_code} for model {self.config.model!r}: {response.text}",
                response=response,
            )
        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise ValueError(f"Gemini returned no candidates: {data}")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts)
        return text, data.get("usageMetadata", {})

    def _call_openai_compatible(self, system_prompt: str, user_prompt: str) -> tuple[str, dict[str, Any]]:
        url = f"{self.config.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }
        base_payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }
        payload_with_json = {**base_payload, "response_format": {"type": "json_object"}}
        response = requests.post(url, headers=headers, json=payload_with_json, timeout=self.config.timeout)
        if response.status_code == 400:
            # Some providers/models reject response_format; retry without it.
            response = requests.post(url, headers=headers, json=base_payload, timeout=self.config.timeout)
        response.raise_for_status()
        data = response.json()
        choices = data.get("choices", [])
        if not choices:
            raise ValueError(f"Provider returned no choices: {data}")
        text = choices[0].get("message", {}).get("content", "")
        return text, data.get("usage", {})

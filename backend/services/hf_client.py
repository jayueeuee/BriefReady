"""Hugging Face Inference Providers client with structured JSON output and fallback."""

from dataclasses import dataclass
import json
import logging
import re
import time
from typing import Any

import httpx

from backend.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Raised when the AI inference provider fails or returns unusable output."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass
class AIModelResponse:
    """Raw structured response returned by a Hugging Face Inference Provider."""

    raw_text: str
    parsed_json: dict[str, Any]
    model_name: str


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, stripping markdown code fences if present."""
    if not raw_text or not raw_text.strip():
        raise ValueError("Model returned an empty response.")

    cleaned = raw_text.strip()
    # Strip <think>...</think> reasoning blocks if a reasoning model emits them
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL).strip()

    # Strip markdown ```json ... ``` fences
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate outermost JSON object braces
    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        candidate = cleaned[first_brace : last_brace + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Response did not contain a valid JSON object.")


class HuggingFaceClient:
    """Client for OpenAI-compatible inference providers (Groq, OpenRouter, Hugging Face)."""

    _unsupported_formats: dict[tuple[str, str], set[str]] = {}

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @staticmethod
    def _extract_error_detail(resp: httpx.Response) -> str:
        """Extract a concise human-readable error message from a provider error response."""
        try:
            payload = resp.json()
        except ValueError:
            return ""
        if not isinstance(payload, dict):
            return ""
        err = payload.get("error") or payload.get("message") or payload.get("detail")
        if isinstance(err, dict):
            err = err.get("message") or err.get("error")
        if not isinstance(err, str):
            return ""
        return err.strip()[:240]

    def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        model_name: str | None = None,
    ) -> AIModelResponse:
        """Call the configured OpenAI-compatible chat completions endpoint requesting structured JSON output."""
        provider_name, env_var_name = self.settings.ai_provider_info
        if not self.settings.is_hf_configured:
            raise AIServiceError(
                f"{provider_name} API key is not configured. Set {env_var_name} in your .env file and restart the backend.",
                status_code=503,
            )

        target_model = model_name or self.settings.hf_primary_model
        endpoint = f"{self.settings.hf_api_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.effective_ai_api_key}",
            "Content-Type": "application/json",
        }

        base_payload: dict[str, Any] = {
            "model": target_model,
            "temperature": self.settings.hf_temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        # Try json_schema first; if provider rejects json_schema format, fall back to json_object,
        # then plain text JSON instructions.
        response_formats: list[dict[str, Any] | None] = [
            {
                "type": "json_schema",
                "json_schema": {
                    "name": "BriefReadyAnalysis",
                    "strict": False,
                    "schema": json_schema,
                },
            },
            {"type": "json_object"},
            None,
        ]

        unsupported = self._unsupported_formats.setdefault((endpoint, target_model), set())
        active_formats = [
            fmt
            for fmt in response_formats
            if fmt is None or fmt.get("type") not in unsupported
        ]

        last_error: Exception | None = None
        timeout = httpx.Timeout(self.settings.hf_request_timeout_seconds)

        with httpx.Client(timeout=timeout) as client:
            for fmt in active_formats:
                payload = dict(base_payload)
                if fmt is not None:
                    payload["response_format"] = fmt
                rate_limit_retried = False
                while True:
                    try:
                        resp = client.post(endpoint, headers=headers, json=payload)
                    except httpx.TimeoutException as exc:
                        logger.warning("%s request timed out for model=%s", provider_name, target_model)
                        raise AIServiceError(
                            f"AI model '{target_model}' timed out after "
                            f"{self.settings.hf_request_timeout_seconds}s.",
                            status_code=504,
                        ) from exc
                    except httpx.RequestError as exc:
                        logger.warning("%s network error for model=%s: %s", provider_name, target_model, type(exc).__name__)
                        raise AIServiceError(
                            f"Could not reach {provider_name} ({endpoint}). Please check network connectivity.",
                            status_code=502,
                        ) from exc

                    if resp.status_code == 429 and not rate_limit_retried:
                        detail = self._extract_error_detail(resp)
                        resp_headers = getattr(resp, "headers", None) or {}
                        retry_after_raw = resp_headers.get("retry-after") or resp_headers.get("Retry-After")
                        is_size_limit = "too large" in detail.lower() or "exceed" in detail.lower()
                        try:
                            header_wait = float(retry_after_raw) if retry_after_raw is not None else 0.0
                        except ValueError:
                            header_wait = 0.0
                        body_match = re.search(r"try again in\s+([\d.]+)s", detail, flags=re.IGNORECASE)
                        body_wait = float(body_match.group(1)) if body_match else 0.0
                        wait_seconds = max(header_wait, body_wait)
                        if not is_size_limit and 0 < wait_seconds <= 25:
                            logger.info(
                                "%s rate limit for %s; waiting %.1fs before retry.",
                                provider_name,
                                target_model,
                                wait_seconds + 0.5,
                            )
                            time.sleep(wait_seconds + 0.5)
                            rate_limit_retried = True
                            continue
                    break

                if resp.status_code in (400, 422) and fmt is not None:
                    # Provider or model may not support this response_format mode; remember and try next mode.
                    fmt_type = str(fmt.get("type") or "")
                    if fmt_type:
                        unsupported.add(fmt_type)
                    logger.info(
                        "Model %s rejected response_format=%s (status %s); trying fallback format.",
                        target_model,
                        fmt_type,
                        resp.status_code,
                    )
                    last_error = AIServiceError(
                        f"Model returned status {resp.status_code}", status_code=502
                    )
                    continue

                if resp.status_code == 401 or resp.status_code == 403:
                    detail = self._extract_error_detail(resp)
                    suffix = f" ({detail})" if detail else ""
                    raise AIServiceError(
                        f"{provider_name} authentication failed{suffix}. "
                        f"Please verify {env_var_name} in .env and restart the backend.",
                        status_code=502,
                    )

                if resp.status_code == 402:
                    detail = self._extract_error_detail(resp)
                    msg = (
                        f"{provider_name} credits required (HTTP 402): {detail}"
                        if detail
                        else f"{provider_name} requires pre-paid credits or a PRO subscription (HTTP 402)."
                    )
                    raise AIServiceError(msg, status_code=402)

                if resp.status_code == 429:
                    detail = self._extract_error_detail(resp)
                    suffix = f": {detail}" if detail else "."
                    raise AIServiceError(
                        f"{provider_name} rate limit reached for '{target_model}'{suffix}",
                        status_code=503,
                    )

                if resp.status_code >= 500:
                    detail = self._extract_error_detail(resp)
                    suffix = f": {detail}" if detail else "."
                    raise AIServiceError(
                        f"{provider_name} provider error (HTTP {resp.status_code}) for model '{target_model}'{suffix}",
                        status_code=502,
                    )

                if resp.status_code >= 400:
                    detail = self._extract_error_detail(resp)
                    suffix = f": {detail}" if detail else "."
                    raise AIServiceError(
                        f"AI provider rejected the request (HTTP {resp.status_code}){suffix}",
                        status_code=502,
                    )

                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    raise AIServiceError(
                        f"Model '{target_model}' returned no completion choices.",
                        status_code=502,
                    )

                message = choices[0].get("message") or {}
                if message.get("refusal"):
                    raise AIServiceError(
                        f"Model '{target_model}' refused to analyze the request.",
                        status_code=502,
                    )

                raw_text = str(message.get("content") or "")
                try:
                    parsed = extract_json_object(raw_text)
                except ValueError as exc:
                    raise AIServiceError(
                        f"Model '{target_model}' returned invalid JSON output.",
                        status_code=502,
                    ) from exc

                return AIModelResponse(
                    raw_text=raw_text,
                    parsed_json=parsed,
                    model_name=target_model,
                )

        raise last_error or AIServiceError("AI inference request failed.", status_code=502)

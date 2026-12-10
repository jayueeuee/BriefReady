"""Hugging Face Inference Providers client with structured JSON output and fallback."""

from dataclasses import dataclass
import json
import logging
import re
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
    """Client for Hugging Face Inference Providers OpenAI-compatible chat completions."""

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
        """Call Hugging Face Router chat completions requesting structured JSON output."""
        if not self.settings.is_hf_configured:
            raise AIServiceError(
                "AI provider API key is not configured. Set OPENROUTER_API_KEY or HF_API_TOKEN in your .env file.",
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

        last_error: Exception | None = None
        timeout = httpx.Timeout(self.settings.hf_request_timeout_seconds)

        with httpx.Client(timeout=timeout) as client:
            for fmt in response_formats:
                payload = dict(base_payload)
                if fmt is not None:
                    payload["response_format"] = fmt
                try:
                    resp = client.post(endpoint, headers=headers, json=payload)
                except httpx.TimeoutException as exc:
                    logger.warning("HF request timed out for model=%s", target_model)
                    raise AIServiceError(
                        f"AI model '{target_model}' timed out after "
                        f"{self.settings.hf_request_timeout_seconds}s.",
                        status_code=504,
                    ) from exc
                except httpx.RequestError as exc:
                    logger.warning("HF network error for model=%s: %s", target_model, type(exc).__name__)
                    raise AIServiceError(
                        "Could not reach Hugging Face Inference Providers. Please check network connectivity.",
                        status_code=502,
                    ) from exc

                if resp.status_code in (400, 422) and fmt is not None:
                    # Provider or model may not support this response_format mode; try next mode.
                    logger.info(
                        "Model %s rejected response_format=%s (status %s); trying fallback format.",
                        target_model,
                        fmt.get("type"),
                        resp.status_code,
                    )
                    last_error = AIServiceError(
                        f"Model returned status {resp.status_code}", status_code=502
                    )
                    continue

                if resp.status_code == 401 or resp.status_code == 403:
                    raise AIServiceError(
                        "Hugging Face authentication failed. Please verify HF_API_TOKEN permissions.",
                        status_code=502,
                    )

                if resp.status_code == 402:
                    detail = self._extract_error_detail(resp)
                    msg = (
                        f"Hugging Face Inference Providers credits required (HTTP 402): {detail}"
                        if detail
                        else "Hugging Face Inference Providers requires pre-paid credits or a PRO subscription (HTTP 402)."
                    )
                    raise AIServiceError(msg, status_code=402)

                if resp.status_code == 429:
                    raise AIServiceError(
                        "Hugging Face rate limit reached. Please wait a moment and try again.",
                        status_code=503,
                    )

                if resp.status_code >= 500:
                    raise AIServiceError(
                        f"Hugging Face provider error (HTTP {resp.status_code}) for model '{target_model}'.",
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

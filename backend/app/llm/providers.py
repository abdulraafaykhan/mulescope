"""LLM providers: the ``LLMProvider`` interface, its value objects, and Groq and Gemini.

Every provider is substitutable behind ``LLMProvider``: it takes an ``LlmRequest``
and returns raw JSON text plus token counts. Retries, caching, the semaphore and
schema validation live in ``llm/client.py``, so providers stay thin. The
deterministic fallback is not a provider: each agent falls back to its template
implementation (``agents/template_*.py``).

Groq and Gemini talk to their HTTPS JSON APIs (httpx, async). Groq exposes an
OpenAI-compatible chat endpoint; we ask for a JSON object. The Gemini
``generateContent`` call is asked for ``application/json``. Both map HTTP 429, 408
and 5xx (and transport errors) to a retryable ``ProviderError`` and honour
``Retry-After``. A timeout is a non-retryable ``ProviderError``. Base URLs come
from ``config/llm.yaml``; keys from settings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

import httpx


@dataclass(frozen=True)
class LlmRequest:
    """One structured-output call.

    Attributes:
        system: System prompt (versioned file content).
        user: User message; untrusted text is already wrapped in ``<untrusted_data>``.
        model: Provider model id from ``config/llm.yaml``.
        temperature: Sampling temperature (0 for reproducibility).
        max_tokens: Output token budget.
        reasoning_effort: ``low``, ``medium`` or ``high`` for providers that
            support it (Groq gpt-oss); ``None`` keeps the provider default.
    """

    system: str
    user: str
    model: str
    temperature: float
    max_tokens: int
    reasoning_effort: str | None = None


@dataclass(frozen=True)
class LlmResponse:
    """Raw provider output.

    Attributes:
        text: The model's JSON text (not yet validated).
        tokens_in: Prompt tokens reported by the provider.
        tokens_out: Completion tokens reported by the provider.
        model: Model id that served the request.
    """

    text: str
    tokens_in: int
    tokens_out: int
    model: str


class ProviderError(Exception):
    """A provider call failed.

    Args:
        message: What went wrong (never includes the API key).
        retryable: True for rate limits, timeouts and 5xx responses.
        retry_after: Seconds the provider asked us to wait, if it said.
        status: HTTP status of the response, ``None`` for transport errors.
    """

    def __init__(
        self,
        message: str,
        *,
        retryable: bool,
        retry_after: float | None = None,
        status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after
        self.status = status


class LLMProvider(Protocol):
    """A chat model that returns JSON text for a request."""

    name: str

    async def complete(self, request: LlmRequest) -> LlmResponse:
        """Run one request.

        Raises:
            ProviderError: On any HTTP, quota or response-shape failure.
        """
        ...

    async def aclose(self) -> None:
        """Release the HTTP client."""
        ...


# --- HTTP providers -------------------------------------------------------------

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}
ERROR_BODY_MAX = 200
# Long enough to keep the limit, used and requested token counts of a Groq 429.
MESSAGE_MAX = 260
_ORGANIZATION = re.compile(r" in organization `[^`]*`")
FAILED_GENERATION_MAX = 400


def _error_text(resp: httpx.Response) -> str:
    """Short error text: status, provider error code, message and a ``failed_generation`` excerpt.

    Why: Groq answers HTTP 400 ``json_validate_failed`` with the rejected
    model output in ``failed_generation``; a plain prefix of the body cut it
    off and made the cause invisible. Never includes the request or the key.
    """
    try:
        error = resp.json()["error"]
        code = error.get("code") or error.get("type") or ""
        # The organization id adds nothing to a diagnosis and eats the character budget.
        message = _ORGANIZATION.sub("", str(error.get("message", "")))[:MESSAGE_MAX]
        head = f"HTTP {resp.status_code} {code}".strip() + f": {message}"
        if "failed_generation" not in error:
            return head
        # An empty value is informative too: the model produced no JSON at all.
        return f"{head}; failed_generation: {str(error['failed_generation'])[:FAILED_GENERATION_MAX]!r}"
    except (ValueError, KeyError, TypeError, AttributeError):
        return f"HTTP {resp.status_code}: {resp.text[:ERROR_BODY_MAX]}"


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("retry-after")
    try:
        return float(value) if value else None
    except ValueError:
        return None


async def _post(client: httpx.AsyncClient, url: str, body: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    try:
        resp = await client.post(url, json=body, headers=headers)
    except httpx.TimeoutException as exc:
        # Not retryable: LlmClient moves to the next model after a timeout.
        raise ProviderError(f"timeout: {type(exc).__name__}", retryable=False) from exc
    except httpx.TransportError as exc:
        raise ProviderError(f"transport error: {type(exc).__name__}", retryable=True) from exc
    if resp.status_code >= 400:
        # Error bodies can be long; keep the start for diagnostics, never the request.
        raise ProviderError(
            _error_text(resp),
            retryable=resp.status_code in RETRYABLE_STATUS,
            retry_after=_retry_after(resp),
            status=resp.status_code,
        )
    data: dict[str, Any] = resp.json()
    return data


class GroqProvider:
    """Groq chat completions (OpenAI-compatible) with JSON-object output."""

    name = "groq"

    def __init__(self, api_key: str, base_url: str, timeout: float) -> None:
        self._key = api_key
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._client = httpx.AsyncClient(timeout=timeout)

    async def complete(self, request: LlmRequest) -> LlmResponse:
        body = {
            "model": request.model,
            "messages": [{"role": "system", "content": request.system}, {"role": "user", "content": request.user}],
            "temperature": request.temperature,
            "max_completion_tokens": request.max_tokens,
            "response_format": {"type": "json_object"},
        }
        if request.reasoning_effort:
            # gpt-oss spends completion tokens on reasoning; low keeps room for the JSON.
            body["reasoning_effort"] = request.reasoning_effort
        data = await _post(self._client, self._url, body, {"Authorization": f"Bearer {self._key}"})
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("unexpected Groq response shape", retryable=False) from exc
        usage = data.get("usage") or {}
        return LlmResponse(text=text, tokens_in=int(usage.get("prompt_tokens", 0)), tokens_out=int(usage.get("completion_tokens", 0)), model=str(data.get("model", request.model)))

    async def aclose(self) -> None:
        await self._client.aclose()


class GeminiProvider:
    """Gemini ``generateContent`` with JSON output."""

    name = "gemini"

    def __init__(self, api_key: str, base_url: str, timeout: float) -> None:
        self._key = api_key
        self._base = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout)

    async def complete(self, request: LlmRequest) -> LlmResponse:
        body = {
            "systemInstruction": {"parts": [{"text": request.system}]},
            "contents": [{"role": "user", "parts": [{"text": request.user}]}],
            "generationConfig": {"temperature": request.temperature, "maxOutputTokens": request.max_tokens, "responseMimeType": "application/json"},
        }
        url = f"{self._base}/models/{request.model}:generateContent"
        data = await _post(self._client, url, body, {"x-goog-api-key": self._key})
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except (KeyError, IndexError, TypeError) as exc:
            reason = (data.get("promptFeedback") or {}).get("blockReason") or (data.get("candidates") or [{}])[0].get("finishReason")
            raise ProviderError(f"unexpected Gemini response (reason {reason})", retryable=False) from exc
        usage = data.get("usageMetadata") or {}
        out = int(usage.get("candidatesTokenCount", 0)) + int(usage.get("thoughtsTokenCount", 0))
        return LlmResponse(text=text, tokens_in=int(usage.get("promptTokenCount", 0)), tokens_out=out, model=str(data.get("modelVersion", request.model)))

    async def aclose(self) -> None:
        await self._client.aclose()

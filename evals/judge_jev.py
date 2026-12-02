"""The real judge: a Jev-compatible service (TypeSafe's Jev or Codiv's OpenJev) over HTTPS.

One request per sentence. The adapter owns everything about the network: the
bearer key, a ceiling on requests per minute, a limit on requests in flight, and
retries with backoff on rate limits and server errors. Any failure it cannot get
past becomes ``JudgeUnavailable`` so the caller can record "judge unavailable" and
carry on. The key is never logged or put in an error message.

Called by ``evals/judge_calibration.py`` (and later by the harness).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Any

import httpx

from backend.app.core.evals_config import JudgeConfig
from backend.app.domain.judge_questions import (
    CONTRADICTS,
    RELATION,
    SAME_SUBJECT,
    SAYS_NOTHING,
    SUPPORTS,
)
from evals.judge_port import JudgeUnavailable, SupportJudgement, zone_of
from evals.judge_questions import build_request

SECONDS_PER_MINUTE = 60.0
MS_PER_SECOND = 1000
RETRYABLE = frozenset({HTTPStatus.TOO_MANY_REQUESTS, *range(500, 600)})
AUTH_FAILED = frozenset({HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN})


class JevSupportJudge:
    """``SupportJudge`` backed by the Jev-compatible HTTP API."""

    def __init__(
        self,
        config: JudgeConfig,
        api_key: str,
        transport: httpx.AsyncBaseTransport | None = None,
        provider: str | None = None,
    ) -> None:
        """Create the judge for one service.

        Args:
            config: Judge settings (limits, thresholds and the list of services).
            api_key: Key of the chosen service. Never logged.
            transport: Replaces the network in tests.
            provider: Short name of the service (``typesafe``, ``codiv``); the default if None.
        """
        self._cfg = config
        self._provider = config.provider(provider)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._client = httpx.AsyncClient(
            base_url=self._provider.base_url, timeout=config.timeout_seconds, transport=transport
        )
        self._slots = asyncio.Semaphore(config.max_concurrency)
        self._gap = SECONDS_PER_MINUTE / config.requests_per_minute
        self._next_start = 0.0
        self._pace_lock = asyncio.Lock()

    async def judge(self, claim: str, evidence: Sequence[Mapping[str, Any]]) -> SupportJudgement:
        """See ``SupportJudge.judge``. Raises ``JudgeUnavailable`` on any unrecoverable failure."""
        cfg = self._cfg
        body = build_request(
            claim, evidence, self._provider.model, cfg.evidence_chars, cfg.data_chars
        )
        data, latency_ms = await self._post(body)
        return self._parse(data, latency_ms)

    async def aclose(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()

    async def _pace(self) -> None:
        """Wait so that requests start at least ``60 / requests_per_minute`` seconds apart."""
        async with self._pace_lock:
            wait = self._next_start - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._next_start = time.monotonic() + self._gap

    async def _post(self, body: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """Send one request. Returns the reply and how long the successful request took (ms)."""
        cfg = self._cfg
        delay = cfg.backoff_seconds
        last = "no attempt made"
        for attempt in range(cfg.max_attempts):
            await self._pace()
            try:
                async with self._slots:
                    started = time.monotonic()
                    resp = await self._client.post(
                        self._provider.path, json=body, headers=self._headers
                    )
                    elapsed_ms = round((time.monotonic() - started) * MS_PER_SECOND)
            except httpx.TransportError as exc:
                last = f"transport error: {type(exc).__name__}"
            else:
                if resp.status_code in AUTH_FAILED:
                    raise JudgeUnavailable(f"judge rejected the key (HTTP {resp.status_code})")
                if resp.status_code == HTTPStatus.OK:
                    data: dict[str, Any] = resp.json()
                    return data, elapsed_ms
                last = f"HTTP {resp.status_code}"
                if resp.status_code not in RETRYABLE:
                    raise JudgeUnavailable(last)
                retry_after = resp.headers.get("retry-after")
                if retry_after and retry_after.replace(".", "", 1).isdigit():
                    delay = max(delay, float(retry_after))
            if attempt < cfg.max_attempts - 1:
                await asyncio.sleep(delay)
                delay *= 2
        raise JudgeUnavailable(f"judge failed after {cfg.max_attempts} attempts: {last}")

    def _parse(self, data: Mapping[str, Any], latency_ms: int) -> SupportJudgement:
        try:
            answers = data["answers"]
            relation = answers[RELATION]
            probs = relation["probabilities"]
            p_supports = float(probs[SUPPORTS])
            return SupportJudgement(
                p_supports=p_supports,
                p_contradicts=float(probs[CONTRADICTS]),
                p_says_nothing=float(probs[SAYS_NOTHING]),
                same_subject=float(answers[SAME_SUBJECT]["noul"]),
                confidence=float(relation["confidence"]),
                zone=zone_of(p_supports, self._cfg.backed_at, self._cfg.not_backed_at),
                latency_ms=latency_ms,
                tokens_in=int((data.get("usage") or {}).get("input_tokens", 0)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise JudgeUnavailable(f"unexpected judge reply: {type(exc).__name__}") from exc

"""The response cache seen by ``LlmClient``: its port, its key, and the write-only mode.

``CachePort`` is what the client needs from ``llm_cache`` (the Mongo class
``MongoLlmCacheRepository`` satisfies it). ``cache_key`` makes the lookup key.
``WriteOnlyCache`` backs ``uv run evals --fresh``: an eval run should measure
what the models say now, not replay saved answers, but the new answers are
still stored so later runs and tests can reuse them. Built by
``llm/factory.py`` when ``cache_reads`` is off.
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Protocol

__all__ = ["CachePort", "WriteOnlyCache", "cache_key"]


class CachePort(Protocol):
    async def get(self, key: str) -> dict[str, Any] | None: ...
    async def put(self, key: str, *, model: str, prompt_version: str, response: dict[str, Any], tokens: dict[str, int], now: Any) -> None: ...


def cache_key(model: str, prompt_version: str, system: str, user: str) -> str:
    """Stable key: same model, prompt version and input give the same key."""
    return hashlib.sha256("\x1f".join((model, prompt_version, system, user)).encode()).hexdigest()


class WriteOnlyCache:
    """Cache that never returns a saved answer but still saves new ones."""

    def __init__(self, inner: CachePort) -> None:
        self._inner = inner

    async def get(self, key: str) -> dict[str, Any] | None:
        """Always a miss, so the client calls the model."""
        return None

    async def put(
        self,
        key: str,
        *,
        model: str,
        prompt_version: str,
        response: dict[str, Any],
        tokens: dict[str, int],
        now: datetime,
    ) -> None:
        """Forward to the real cache, replacing any older answer under the same key."""
        await self._inner.put(
            key,
            model=model,
            prompt_version=prompt_version,
            response=response,
            tokens=tokens,
            now=now,
        )

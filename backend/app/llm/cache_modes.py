"""Cache wrappers for ``LlmClient`` that change how the response cache is used.

``WriteOnlyCache`` backs ``uv run evals --fresh``: an eval run should measure
what the models say now, not replay saved answers, but the new answers are
still stored so later runs and tests can reuse them. Built by
``llm/factory.py`` when ``cache_reads`` is off.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.app.llm.client import CachePort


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

"""Unit tests for the write-only cache used by ``uv run evals --fresh``."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from backend.app.agents.suite import AgentSuite
from backend.app.llm.cache_modes import WriteOnlyCache
from backend.app.llm.client import CachePort
from backend.app.llm.factory import build_agent_suite

pytestmark = pytest.mark.unit

NOW = datetime(2025, 1, 1, tzinfo=UTC)


class _MemoryCache:
    """Stands in for the llm_cache repository."""

    def __init__(self) -> None:
        self.docs: dict[str, dict[str, Any]] = {}
        self.gets = 0

    async def get(self, key: str) -> dict[str, Any] | None:
        self.gets += 1
        return self.docs.get(key)

    async def put(
        self,
        key: str,
        *,
        model: str,
        prompt_version: str,
        response: dict[str, Any],
        tokens: dict[str, int],
        now: Any,
    ) -> None:
        self.docs[key] = {
            "model": model,
            "prompt_version": prompt_version,
            "response": response,
            "tokens": tokens,
            "created_at": now,
        }


async def test_get_misses_even_when_the_real_cache_holds_the_key() -> None:
    real = _MemoryCache()
    await real.put(
        "k", model="m", prompt_version="v1", response={"a": 1}, tokens={"in": 1, "out": 2}, now=NOW
    )
    cache: CachePort = WriteOnlyCache(real)
    assert await real.get("k") is not None
    assert await cache.get("k") is None


async def test_get_does_not_touch_the_real_cache() -> None:
    real = _MemoryCache()
    await WriteOnlyCache(real).get("k")
    assert real.gets == 0


async def test_put_is_forwarded_and_replaces_the_older_answer() -> None:
    real = _MemoryCache()
    cache = WriteOnlyCache(real)
    await cache.put(
        "k",
        model="old",
        prompt_version="v1",
        response={"a": 1},
        tokens={"in": 1, "out": 1},
        now=NOW,
    )
    await cache.put(
        "k",
        model="new",
        prompt_version="v1",
        response={"a": 2},
        tokens={"in": 3, "out": 4},
        now=NOW,
    )
    assert real.docs["k"]["model"] == "new"
    assert real.docs["k"]["response"] == {"a": 2}
    assert real.docs["k"]["tokens"] == {"in": 3, "out": 4}


@pytest.mark.parametrize(("cache_reads", "wrapped"), [(True, False), (False, True)])
def test_live_factory_wraps_the_cache_only_when_reads_are_off(
    monkeypatch: pytest.MonkeyPatch, cache_reads: bool, wrapped: bool
) -> None:
    import backend.app.llm.factory as factory
    from backend.app.core.clock import SystemClock
    from backend.app.core.config_files import load_llm_config
    from backend.app.core.settings import CONFIG_DIR

    seen: list[Any] = []

    class _Client:
        def __init__(
            self, providers: Any, limits: Any, cache: Any, clock: Any, sink: Any = None
        ) -> None:
            seen.append(cache)

    monkeypatch.setattr(factory, "LlmClient", _Client)
    monkeypatch.setattr(factory, "build_live_suite", lambda *a, **k: AgentSuite())
    real = _MemoryCache()
    factory.build_agent_suite(
        llm_mode="live",
        cfg=load_llm_config(CONFIG_DIR),
        groq_key="k",
        gemini_key=None,
        cache=real,
        call_log=None,
        clock=SystemClock(), str_sections=[], tipping_terms=[], cache_reads=cache_reads,
    )  # fmt: skip
    assert isinstance(seen[0], WriteOnlyCache) is wrapped
    assert (seen[0] is real) is not wrapped


@pytest.mark.parametrize("cache_reads", [True, False])
def test_fallback_mode_builds_the_template_suite_either_way(cache_reads: bool) -> None:
    from backend.app.core.clock import SystemClock
    from backend.app.core.config_files import load_llm_config
    from backend.app.core.settings import CONFIG_DIR

    suite = build_agent_suite(
        llm_mode="fallback",
        cfg=load_llm_config(CONFIG_DIR),
        groq_key="k",
        gemini_key=None,
        cache=_MemoryCache(),
        call_log=None,
        clock=SystemClock(), str_sections=[], tipping_terms=[], cache_reads=cache_reads,
    )  # fmt: skip
    assert type(suite) is AgentSuite

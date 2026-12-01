"""How an eval run is paced and which planted cases it covers. Called by ``evals/run.py`` and ``evals/harness.py``.

Pacing: pause between eval cases so the models' per-minute token allowance can
refill. Groq's free tier gives each model 8,000 tokens per minute and one case
spends several thousand, so back-to-back cases run into HTTP 429.

Selection: a full live eval costs about 600k tokens, so a live run is usually a
small sample. ``--limit`` alone takes the first cases alphabetically (all
"ambiguous"), which tells you nothing about the mule narratives. The selection
options pick a spread instead.

Pure, no database or model dependencies, so both are easy to test.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import Any

Sleep = Callable[[float], Awaitable[None]]


async def run_paced[T](
    items: Iterable[T],
    *,
    makes_model_calls: Callable[[T], bool],
    process: Callable[[T], Awaitable[None]],
    pause_seconds: float = 0.0,
    sleep: Sleep = asyncio.sleep,
    on_wait: Callable[[float], None] | None = None,
) -> None:
    """Process items one after another, waiting between those that call a model.

    The wait happens just before an item that makes model calls, and only if an
    earlier item already did. So there is no wait before the first one, none
    after the last one, and none around items that make no model calls (cases
    already scored by ``--resume``, accounts with no case).

    Args:
        items: Work items, processed in order.
        makes_model_calls: True when processing the item will use model tokens.
        process: Handles one item.
        pause_seconds: Seconds to wait between model-calling items; 0 disables pacing.
        sleep: Awaitable sleep function; replaced in tests.
        on_wait: Called with the wait length just before each wait.

    Raises:
        ValueError: If ``pause_seconds`` is negative.
    """
    if pause_seconds < 0:
        raise ValueError("pause_seconds must not be negative")
    used_model = False
    for item in items:
        if makes_model_calls(item):
            if used_model and pause_seconds > 0:
                if on_wait is not None:
                    on_wait(pause_seconds)
                await sleep(pause_seconds)
            used_model = True
        await process(item)


def select_cases(
    truth: list[dict[str, Any]],
    scenarios: Sequence[str] = (),
    per_scenario: int | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return the planted cases to evaluate, in their original order.

    Args:
        truth: Answer-key records, each with a ``scenario_type`` such as ``mule.classic``.
        scenarios: Scenario types (``mule.classic``) or whole families (``mule``) to keep.
            Empty keeps everything.
        per_scenario: Keep only the first N cases of each scenario type.
        limit: Keep only the first N cases after the other filters.

    Returns:
        The selected records.
    """
    chosen = truth
    if scenarios:
        wanted = set(scenarios)
        chosen = [
            t
            for t in chosen
            if t["scenario_type"] in wanted or t["scenario_type"].split(".", 1)[0] in wanted
        ]
    if per_scenario:
        seen: dict[str, int] = {}
        kept: list[dict[str, Any]] = []
        for t in chosen:
            count = seen.get(t["scenario_type"], 0)
            if count < per_scenario:
                kept.append(t)
            seen[t["scenario_type"]] = count + 1
        chosen = kept
    return chosen[:limit] if limit else chosen

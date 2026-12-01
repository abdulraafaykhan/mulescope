"""Choose which planted cases an eval run covers. Pure, no I/O; called by ``evals/cli.py``.

A full live eval costs about 600k tokens, so a live run is usually a small
sample. ``--limit`` alone takes the first cases alphabetically (all
"ambiguous"), which tells you nothing about the mule narratives. These options
pick a spread instead.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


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

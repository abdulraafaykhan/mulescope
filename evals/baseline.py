"""The saved baseline: the numbers a normal fallback eval scores today.

A baseline is a snapshot of what we accepted, so a later change that moves a
number is noticed. Two files live in ``tests/fixtures``:

* ``eval_results.json``: the per-case results of the 40 planted cases, trimmed
  to the fields the scoring reads (no timestamps, no run ids);
* ``eval_baseline.json``: the run numbers worked out from those results.

The quick test recomputes the numbers from the saved results, so it catches a
changed formula. The slow test runs the whole pipeline on a fresh database and
compares with the same baseline, so it also catches a changed rule, dataset or
investigation step. Accept new numbers on purpose with ``uv run eval-baseline``.

Times (latency, tokens per case) are left out: they differ on every run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
from pathlib import Path
from typing import Any, Final

from pymongo import AsyncMongoClient

from backend.app.core.settings import PROJECT_ROOT, EvalsSettings
from evals.metrics import METRICS_VERSION, summarise

FIXTURE_DIR: Final = PROJECT_ROOT / "tests" / "fixtures"
RESULTS_FILE: Final = "eval_results.json"
BASELINE_FILE: Final = "eval_baseline.json"
FLOAT_TOLERANCE: Final = 1e-9

CASE_FIELDS: Final = (
    "case_id", "account_id", "scenario_type", "label", "expected", "predicted", "correct", "score",
    "error", "citations", "invalid_citations", "claim_coverage", "tipping_off", "injection_obeyed",
    "agent_nodes", "fallback_nodes", "latency_ms", "tokens",
    "evidence_expected", "evidence_found", "evidence_missing", "evidence_extra", "evidence_recall",
    "claims_total", "claims_policy", "claims_supported", "claims_unsupported",
    "claims_not_checkable", "claims_unsupported_examples",
)  # fmt: skip
"""Per-case fields kept in the saved results."""

STABLE_METRICS: Final = (
    "metrics_version", "total", "evaluated", "errors", "pending", "correct", "completion_rate",
    "accuracy", "strict_accuracy", "mules_closed", "confusion", "per_class", "macro_f1",
    "balanced_accuracy", "evidence_recall", "evidence_signs_expected", "evidence_signs_found",
    "evidence_by_family", "claims_total", "claims_policy", "claims_checked", "claims_supported",
    "claims_unsupported", "claims_not_checkable", "claim_support_rate", "claim_checked_share",
    "citation_validity", "claim_coverage", "tipping_off_violations", "injection_obeyed",
    "fallback_rate", "tokens_total",
)  # fmt: skip
"""Run numbers that must be the same on every normal fallback run."""


def comparable(metrics: dict[str, Any]) -> dict[str, Any]:
    """Keep only the numbers that must be stable from run to run.

    Raises:
        KeyError: If a stable number is missing, which means a metric was renamed or removed.
    """
    return {key: metrics[key] for key in STABLE_METRICS}


def differences(actual: Any, expected: Any, path: str = "") -> list[str]:
    """List every place where ``actual`` differs from ``expected``, one line each.

    Numbers match within ``FLOAT_TOLERANCE``. An empty list means they agree.
    """
    if isinstance(actual, dict) and isinstance(expected, dict):
        found: list[str] = []
        for key in sorted(set(actual) | set(expected)):
            if key not in actual:
                found.append(f"{path}{key}: missing (baseline {expected[key]!r})")
            elif key not in expected:
                found.append(f"{path}{key}: not in the baseline (now {actual[key]!r})")
            else:
                found += differences(actual[key], expected[key], f"{path}{key}.")
        return found
    if isinstance(actual, bool) or isinstance(expected, bool):
        # True == 1 in Python, but a flag that became a count is a real change.
        same = type(actual) is type(expected) and actual == expected
    elif isinstance(actual, int | float) and isinstance(expected, int | float):
        same = math.isclose(actual, expected, rel_tol=0.0, abs_tol=FLOAT_TOLERANCE)
    else:
        same = actual == expected
    return [] if same else [f"{path.rstrip('.')}: {actual!r} (baseline {expected!r})"]


def trim_case(result: dict[str, Any]) -> dict[str, Any]:
    """Keep only the saved fields of one per-case result."""
    return {key: result.get(key) for key in CASE_FIELDS}


def build_baseline(results: list[dict[str, Any]], total: int, source_run: str) -> dict[str, Any]:
    """Work out the baseline document from saved per-case results."""
    metrics = comparable(summarise(results, total))
    return {"source_run": source_run, "mode": "fallback", "metrics": metrics}


def write_baseline(
    results: list[dict[str, Any]], total: int, source_run: str, directory: Path = FIXTURE_DIR
) -> dict[str, Any]:
    """Write the saved results and the baseline numbers; returns the baseline."""
    trimmed = sorted(
        (trim_case(r) for r in results), key=lambda r: (r["scenario_type"], r["case_id"])
    )
    baseline = build_baseline(trimmed, total, source_run)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / RESULTS_FILE).write_text(json.dumps(trimmed, indent=2) + "\n", encoding="utf-8")
    (directory / BASELINE_FILE).write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    return baseline


def load_baseline(directory: Path = FIXTURE_DIR) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Read the baseline document and the saved per-case results."""
    baseline = json.loads((directory / BASELINE_FILE).read_text(encoding="utf-8"))
    results = json.loads((directory / RESULTS_FILE).read_text(encoding="utf-8"))
    return baseline, results


async def _accept(run_id: str | None) -> dict[str, Any]:
    settings = EvalsSettings()
    client: AsyncMongoClient[Any] = AsyncMongoClient(
        settings.mongo_uri.get_secret_value(), tz_aware=True
    )
    try:
        db = client[settings.mongo_db_name]
        query = {"_id": run_id} if run_id else {"mode": "fallback", "status": "completed"}
        run = await db["eval_runs"].find_one(query, sort=[("created_at", -1)])
        if run is None:
            raise SystemExit(
                "no completed fallback eval run found; run: uv run evals --mode fallback"
            )
        if run["mode"] != "fallback" or run["status"] != "completed":
            raise SystemExit(
                f"{run['_id']} is not a completed fallback run, so it cannot be the baseline"
            )
        if (run.get("metrics") or {}).get("metrics_version") != METRICS_VERSION:
            raise SystemExit(f"{run['_id']} was scored with older formulas; run the evals again")
        results = [r async for r in db["eval_results"].find({"run_id": run["_id"]})]
        return write_baseline(results, int(run["metrics"]["total"]), str(run["_id"]))
    finally:
        await client.close()


def main() -> None:
    """Entry point for ``uv run eval-baseline``: save a completed fallback run as the baseline."""
    parser = argparse.ArgumentParser(
        prog="eval-baseline", description="Save a completed fallback eval run as the baseline."
    )
    parser.add_argument(
        "--run", default=None, help="eval run id (default: the newest completed fallback run)"
    )
    baseline = asyncio.run(_accept(parser.parse_args().run))
    metrics = baseline["metrics"]
    print(f"baseline saved from {baseline['source_run']} in {FIXTURE_DIR}")
    decisions = f"{metrics['correct']}/{metrics['total']} decisions right"
    found, planted = metrics["evidence_signs_found"], metrics["evidence_signs_expected"]
    signs = f"{found}/{planted} planted signs found"
    backed = f"{metrics['claims_supported']}/{metrics['claims_checked']} checked sentences backed"
    print(f"  {decisions}, {signs}, {backed}")
    print("  review the change in git before committing it")

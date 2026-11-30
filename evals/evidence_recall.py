"""Evidence recall: did the investigation find the warning signs we planted?

Each planted case carries the signs its scenario was built to show (for
example "fast exit" or "many senders"). The scoring turns each fired sign into
an evidence item keyed ``signal:<name>``. Recall is the share of planted signs
that really appear in the case's evidence. Pure functions, no I/O. Called by
``evals/harness.py`` per case and ``evals/metrics.py`` per run.

Two rules worth knowing:

* Signs that fire but were not planted ("extra") are reported for information
  only. The scoring rules may fire legitimately on more than the scenario
  author listed, so counting them as failures would punish correct behaviour.
* A case with no planted signs has no recall (``None``), not 100%, so it cannot
  lift the average.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Final

SIGNAL_KEY_PREFIX: Final = "signal:"
"""Evidence keys of fired scoring signals start with this (see graph/nodes/decide.py)."""


def evidence_recall(
    expected_keys: Iterable[str],
    evidence_keys: Iterable[str],
    aliases: Mapping[str, str],
) -> dict[str, Any]:
    """Compare the planted evidence keys with the keys the investigation produced.

    Args:
        expected_keys: Evidence keys planted for the case (the answer key).
        evidence_keys: Keys of the evidence items saved for the case's run.
        aliases: Planted key -> real evidence key, for signs the policy does not
            score under the planted name (from ``config/evals.yaml``).

    Returns:
        ``evidence_expected``, ``evidence_found`` and ``evidence_missing``
        (sorted key lists, after aliases), ``evidence_extra`` (fired signals that
        were not planted) and ``evidence_recall`` (found / expected, or ``None``
        when nothing was planted).
    """
    expected = sorted({aliases.get(key, key) for key in expected_keys})
    present = set(evidence_keys)
    found = [key for key in expected if key in present]
    missing = [key for key in expected if key not in present]
    planted = set(expected)
    extra = sorted(k for k in present if k.startswith(SIGNAL_KEY_PREFIX) and k not in planted)
    return {
        "evidence_expected": expected,
        "evidence_found": found,
        "evidence_missing": missing,
        "evidence_extra": extra,
        "evidence_recall": len(found) / len(expected) if expected else None,
    }


def scenario_family(scenario_type: str) -> str:
    """Return the family of a scenario type: ``mule.classic`` -> ``mule``."""
    return scenario_type.split(".", 1)[0]


def _share(found: int, expected: int) -> float | None:
    return found / expected if expected else None


def evidence_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarise evidence recall for a whole run.

    Only finished cases with planted signs count: a case that crashed is already
    shown as failed, and one with nothing planted has nothing to find. The run
    number is signs found / signs planted (not an average of per-case numbers),
    so a case with many planted signs weighs more.

    Returns:
        ``evidence_recall``, ``evidence_signs_expected``, ``evidence_signs_found``
        and ``evidence_by_family`` (``{family: {expected, found, recall}}``).
    """
    scored = [r for r in results if r.get("error") is None and r.get("evidence_expected")]
    families: dict[str, dict[str, int]] = {}
    for r in scored:
        counts = families.setdefault(
            scenario_family(r["scenario_type"]), {"expected": 0, "found": 0}
        )
        counts["expected"] += len(r["evidence_expected"])
        counts["found"] += len(r["evidence_found"])
    expected = sum(c["expected"] for c in families.values())
    found = sum(c["found"] for c in families.values())
    return {
        "evidence_recall": _share(found, expected),
        "evidence_signs_expected": expected,
        "evidence_signs_found": found,
        "evidence_by_family": {
            family: {**c, "recall": _share(c["found"], c["expected"])}
            for family, c in sorted(families.items())
        },
    }

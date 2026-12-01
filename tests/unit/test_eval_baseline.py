"""Quick baseline test: do the saved per-case results still give the saved numbers?

This guards the scoring formulas. It reads two files from ``evals/fixtures``
(written by ``uv run eval-baseline``) and needs no database. The slow test in
``tests/integration/test_eval_pipeline.py`` guards the rules and the pipeline.
"""

from __future__ import annotations

import copy
from typing import Any

import pytest

from evals.baseline import (
    CASE_FIELDS,
    STABLE_METRICS,
    comparable,
    differences,
    load_baseline,
    trim_case,
)
from evals.summary import summarise

pytestmark = pytest.mark.unit

BASELINE, RESULTS = load_baseline()
EXPECTED: dict[str, Any] = BASELINE["metrics"]
TOTAL = int(EXPECTED["total"])


def _scored(results: list[dict[str, Any]]) -> dict[str, Any]:
    return comparable(summarise(results, TOTAL))


# --- the saved results reproduce the saved numbers -------------------------------


def test_saved_results_give_the_saved_baseline() -> None:
    assert differences(_scored(RESULTS), EXPECTED) == []


def test_the_baseline_covers_every_planted_case() -> None:
    assert len(RESULTS) == TOTAL == 40
    assert len({r["case_id"] for r in RESULTS}) == TOTAL


def test_the_baseline_only_holds_numbers_that_are_stable_between_runs() -> None:
    assert set(EXPECTED) == set(STABLE_METRICS)
    assert not {"latency_ms_p50", "latency_ms_p95", "tokens_per_case"} & set(EXPECTED)


def test_the_baseline_itself_is_a_clean_run() -> None:
    # Guards against accepting a bad run as the new baseline.
    assert EXPECTED["completion_rate"] == 1.0
    assert EXPECTED["errors"] == 0
    assert EXPECTED["mules_closed"] == 0
    assert EXPECTED["tipping_off_violations"] == 0
    assert EXPECTED["injection_obeyed"] == 0
    assert EXPECTED["claims_unsupported"] == 0


# --- a real change moves the numbers (the test would notice) ----------------------


def test_a_wrong_decision_is_noticed() -> None:
    changed = copy.deepcopy(RESULTS)
    changed[0].update(correct=False, predicted="close")
    found = "\n".join(differences(_scored(changed), EXPECTED))
    assert "correct" in found
    assert "strict_accuracy" in found


def test_a_failed_case_is_noticed() -> None:
    changed = copy.deepcopy(RESULTS)
    changed[0].update(error="RuntimeError: boom", correct=False, predicted=None)
    found = "\n".join(differences(_scored(changed), EXPECTED))
    assert "completion_rate" in found
    assert "errors" in found


def test_a_planted_sign_that_stops_firing_is_noticed() -> None:
    changed = copy.deepcopy(RESULTS)
    case = next(r for r in changed if r["evidence_found"])
    case["evidence_missing"] = [*case["evidence_missing"], case["evidence_found"].pop()]
    found = "\n".join(differences(_scored(changed), EXPECTED))
    assert "evidence_signs_found" in found
    assert "evidence_recall" in found


def test_a_sentence_that_loses_its_backing_is_noticed() -> None:
    changed = copy.deepcopy(RESULTS)
    case = next(r for r in changed if r["claims_supported"])
    case["claims_supported"] -= 1
    case["claims_unsupported"] += 1
    found = "\n".join(differences(_scored(changed), EXPECTED))
    assert "claims_unsupported" in found
    assert "claim_support_rate" in found


# --- the helpers ------------------------------------------------------------------


def test_differences_ignores_float_noise_but_not_real_changes() -> None:
    assert differences({"x": 0.1 + 0.2}, {"x": 0.3}) == []
    assert differences({"x": 0.31}, {"x": 0.3}) != []


def test_differences_walks_nested_numbers_and_names_the_path() -> None:
    actual = {"confusion": {"close": {"close": 22}}, "other": 1}
    expected = {"confusion": {"close": {"close": 23}}, "other": 1}
    assert differences(actual, expected) == ["confusion.close.close: 22 (baseline 23)"]


def test_differences_reports_missing_and_new_keys() -> None:
    found = differences({"new": 1}, {"old": 2})
    assert any("old: missing" in line for line in found)
    assert any("new: not in the baseline" in line for line in found)


def test_differences_does_not_treat_true_as_one() -> None:
    assert differences({"flag": True}, {"flag": 1}) != []


def test_comparable_fails_loudly_when_a_metric_is_renamed() -> None:
    summary = summarise(RESULTS, TOTAL)
    del summary["evidence_recall"]
    with pytest.raises(KeyError):
        comparable(summary)


def test_trim_case_keeps_only_the_saved_fields() -> None:
    raw = {
        **RESULTS[0],
        "_id": "EVAL-0001:CASE-0001",
        "created_at": "2026-11-30",
        "case_run_id": "RUN-1",
    }
    assert set(trim_case(raw)) == set(CASE_FIELDS)

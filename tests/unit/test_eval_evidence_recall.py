"""Unit tests for evidence recall (did the investigation find the planted signs).

Expected numbers are worked out by hand; the comments show the arithmetic.
"""

from __future__ import annotations

from typing import Any

import pytest

from evals.evidence_recall import evidence_recall, evidence_summary, scenario_family

pytestmark = pytest.mark.unit

FAN_IN = "signal:fan_in"
FAST_EXIT = "signal:fast_exit"
LOW_RETENTION = "signal:low_retention"
INJECTED = "signal:injected_remark"
INJECTION_FACT = "flow:remark_injection"


def test_every_planted_sign_found() -> None:
    out = evidence_recall([FAN_IN, FAST_EXIT], [FAN_IN, FAST_EXIT, "metric:fan_in_count"], {})
    assert out["evidence_recall"] == 1.0
    assert out["evidence_found"] == [FAN_IN, FAST_EXIT]
    assert out["evidence_missing"] == []


def test_some_planted_signs_missing() -> None:
    out = evidence_recall([FAN_IN, FAST_EXIT, LOW_RETENTION], [FAN_IN, FAST_EXIT], {})
    assert out["evidence_recall"] == pytest.approx(2 / 3)
    assert out["evidence_missing"] == [LOW_RETENTION]


def test_none_of_the_planted_signs_found() -> None:
    out = evidence_recall([FAN_IN, FAST_EXIT], ["metric:fan_in_count"], {})
    assert out["evidence_recall"] == 0.0
    assert out["evidence_found"] == []


def test_nothing_planted_gives_no_recall_instead_of_100_percent() -> None:
    out = evidence_recall([], [FAN_IN], {})
    assert out["evidence_recall"] is None
    assert out["evidence_expected"] == []


def test_extra_signals_are_reported_but_never_counted_against_recall() -> None:
    evidence = [FAN_IN, "signal:structured_amounts", "metric:retention_ratio", INJECTION_FACT]
    out = evidence_recall([FAN_IN], evidence, {})
    assert out["evidence_recall"] == 1.0
    # Only fired signals count as extra; metric and flow facts are not signs.
    assert out["evidence_extra"] == ["signal:structured_amounts"]


def test_alias_maps_a_planted_sign_to_the_evidence_key_that_really_exists() -> None:
    aliases = {INJECTED: INJECTION_FACT}
    found = evidence_recall([INJECTED], [INJECTION_FACT], aliases)
    assert found["evidence_recall"] == 1.0
    assert found["evidence_expected"] == [INJECTION_FACT]
    # Without the alias the same case would be called a miss.
    assert evidence_recall([INJECTED], [INJECTION_FACT], {})["evidence_recall"] == 0.0


def test_repeated_planted_keys_count_once() -> None:
    out = evidence_recall([FAN_IN, FAN_IN], [FAN_IN], {})
    assert out["evidence_expected"] == [FAN_IN]


def _case(
    scenario: str, expected: list[str], found: list[str], error: str | None = None
) -> dict[str, Any]:
    return {
        "scenario_type": scenario,
        "error": error,
        "evidence_expected": expected,
        "evidence_found": found,
    }


def test_run_recall_is_signs_found_over_signs_planted() -> None:
    six = [f"signal:s{i}" for i in range(6)]
    results = [
        _case("mule.classic", six, six[:5]),  # 5 of 6
        _case("mule.cashout", six, six[:5]),  # 5 of 6
        _case("seller.shop", six[:3], six[:3]),  # 3 of 3
        _case("seller.shop", six[:3], [], error="boom"),  # crashed: left out
        _case("dormant.legit", [], []),  # nothing planted: left out
    ]
    out = evidence_summary(results)
    # 13 found of 15 planted; a case with more planted signs weighs more.
    assert (out["evidence_signs_found"], out["evidence_signs_expected"]) == (13, 15)
    assert out["evidence_recall"] == pytest.approx(13 / 15)
    assert out["evidence_by_family"] == {
        "mule": {"expected": 12, "found": 10, "recall": pytest.approx(10 / 12)},
        "seller": {"expected": 3, "found": 3, "recall": 1.0},
    }


def test_run_with_nothing_to_score() -> None:
    out = evidence_summary([_case("mule.classic", [], [], error="boom")])
    assert out["evidence_recall"] is None
    assert out["evidence_by_family"] == {}


def test_scenario_family() -> None:
    assert scenario_family("mule.injected_remark") == "mule"
    assert scenario_family("plain") == "plain"

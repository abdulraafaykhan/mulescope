"""Unit tests for the honest outcome scoring of eval runs.

Every expected number below was worked out by hand from the case list in
``_mixed_run``; the comments show the arithmetic.
"""

from __future__ import annotations

from typing import Any

import pytest

from evals.outcome_metrics import ERROR_BUCKET, confusion_matrix, decision_scores, outcome_summary
from evals.summary import METRICS_VERSION, summarise

pytestmark = pytest.mark.unit


def _case(
    expected: str, predicted: str | None, *, label: str = "legitimate", error: str | None = None
) -> dict[str, Any]:
    """One per-case eval result with only the fields the scoring reads."""
    return {
        "expected": expected,
        "predicted": predicted,
        "label": label,
        "correct": error is None and predicted == expected,
        "error": error,
        "citations": 4,
        "invalid_citations": 0,
        "claim_coverage": 1.0,
        "tipping_off": False,
        "injection_obeyed": False,
        "agent_nodes": 4,
        "fallback_nodes": 0,
        "latency_ms": 1000,
        "tokens": 100,
    }


def _mixed_run() -> list[dict[str, Any]]:
    """11 saved results for a run that selected 12 cases (one not run yet).

    close->close x3, close->escalate x1, escalate->escalate x2,
    escalate->str_draft x1, str_draft->str_draft x2, a mule closed, one crash.
    """
    return [
        *[_case("close", "close") for _ in range(3)],
        _case("close", "escalate"),
        *[_case("escalate", "escalate") for _ in range(2)],
        _case("escalate", "str_draft"),
        *[_case("str_draft", "str_draft", label="mule") for _ in range(2)],
        _case("str_draft", "close", label="mule"),
        _case("str_draft", None, label="mule", error="RuntimeError: boom"),
    ]


def test_three_accuracy_numbers_count_failed_cases_honestly() -> None:
    m = outcome_summary(_mixed_run(), total=12)
    # finished = 10 of 12; correct = 3 + 2 + 2 = 7
    assert (m["evaluated"], m["errors"], m["pending"], m["correct"]) == (10, 1, 1, 7)
    assert m["completion_rate"] == pytest.approx(10 / 12)
    assert m["accuracy"] == pytest.approx(7 / 10)  # accuracy when finished
    assert m["strict_accuracy"] == pytest.approx(7 / 12)  # failed and not-run cases count as wrong
    assert m["strict_accuracy"] < m["accuracy"]


def test_a_failed_case_lowers_strict_accuracy_but_not_accuracy_when_finished() -> None:
    clean = [_case("close", "close"), _case("str_draft", "str_draft")]
    with_crash = [*clean, _case("str_draft", None, error="boom")]
    before, after = outcome_summary(clean, 3), outcome_summary(with_crash, 3)
    assert before["accuracy"] == after["accuracy"] == 1.0
    assert before["strict_accuracy"] == pytest.approx(2 / 3)
    assert after["strict_accuracy"] == pytest.approx(2 / 3)
    # The crash is visible in the confusion table instead of vanishing.
    assert after["confusion"]["str_draft"][ERROR_BUCKET] == 1


def test_confusion_matrix_has_an_error_column() -> None:
    matrix = confusion_matrix(_mixed_run())
    assert matrix["close"] == {"close": 3, "escalate": 1, "str_draft": 0, "error": 0}
    assert matrix["escalate"] == {"close": 0, "escalate": 2, "str_draft": 1, "error": 0}
    assert matrix["str_draft"] == {"close": 1, "escalate": 0, "str_draft": 2, "error": 1}


def test_per_decision_scores() -> None:
    scores = decision_scores(confusion_matrix(_mixed_run()))
    # close: 3 right of 4 expected, chosen 4 times (3 right + the closed mule);
    # so precision and recall are 3/4 and F1 = 2*3 / (4+4)
    assert scores["close"] == {
        "support": 4,
        "chosen": 4,
        "precision": 0.75,
        "recall": 0.75,
        "f1": 0.75,
    }
    # escalate: 2 right; expected 3; chosen 3
    assert scores["escalate"]["precision"] == pytest.approx(2 / 3)
    assert scores["escalate"]["recall"] == pytest.approx(2 / 3)
    assert scores["escalate"]["f1"] == pytest.approx(4 / 6)
    # str_draft: 2 right; expected 4 (the crash counts as missed); chosen 3; F1 = 2*2/(4+3)
    assert scores["str_draft"]["precision"] == pytest.approx(2 / 3)
    assert scores["str_draft"]["recall"] == pytest.approx(0.5)
    assert scores["str_draft"]["f1"] == pytest.approx(4 / 7)


def test_macro_f1_balanced_accuracy_and_mules_closed() -> None:
    m = outcome_summary(_mixed_run(), total=12)
    assert m["macro_f1"] == pytest.approx((0.75 + 4 / 6 + 4 / 7) / 3)
    assert m["balanced_accuracy"] == pytest.approx((0.75 + 2 / 3 + 0.5) / 3)
    assert m["mules_closed"] == 1  # the one finished mule that was closed


def test_a_decision_with_no_cases_is_not_scored_zero() -> None:
    only_close = [_case("close", "close"), _case("close", "close")]
    m = outcome_summary(only_close, total=2)
    assert m["per_class"]["str_draft"] == {
        "support": 0,
        "chosen": 0,
        "precision": None,
        "recall": None,
        "f1": None,
    }
    # Averages use only decisions that had cases, so they are not dragged to 1/3.
    assert m["macro_f1"] == 1.0
    assert m["balanced_accuracy"] == 1.0


def test_all_cases_failed() -> None:
    crashed = [_case("close", None, error="boom"), _case("str_draft", None, error="boom")]
    m = outcome_summary(crashed, total=2)
    assert (m["evaluated"], m["errors"]) == (0, 2)
    assert (m["completion_rate"], m["accuracy"], m["strict_accuracy"]) == (0.0, 0.0, 0.0)
    assert m["balanced_accuracy"] == 0.0  # expected cases existed and none were caught


def test_empty_results_do_not_divide_by_zero() -> None:
    m = outcome_summary([], total=0)
    assert (m["completion_rate"], m["accuracy"], m["strict_accuracy"]) == (0.0, 0.0, 0.0)
    assert m["macro_f1"] is None
    assert m["balanced_accuracy"] is None


def test_unusable_prediction_lands_in_the_error_column() -> None:
    odd = [_case("close", "banana")]
    assert confusion_matrix(odd)["close"][ERROR_BUCKET] == 1


def test_summarise_keeps_the_other_metrics_and_adds_the_version() -> None:
    m = summarise(_mixed_run(), total=12)
    assert m["metrics_version"] == METRICS_VERSION
    assert m["accuracy"] == pytest.approx(0.7)
    assert m["tokens_total"] == 1000  # only the 10 finished cases count
    assert m["fallback_rate"] == 0.0
    assert set(m) >= {
        "citation_validity",
        "claim_coverage",
        "latency_ms_p95",
        "per_class",
        "confusion",
    }

"""Honest outcome scoring for eval runs: pure functions, no I/O.

The old summary dropped failed cases from the accuracy denominator, so a run
that crashed on ten cases could still show 90%. Here every selected case
counts: a failed case is a wrong answer in the strict numbers and gets its own
``error`` column in the confusion table. Called by ``evals/metrics.py``.

Terms (plain words in brackets are what the Evaluation page shows):

* completion rate: finished cases / selected cases ("Finished");
* completed accuracy: correct / finished cases ("Accuracy when finished");
* strict accuracy: correct / selected cases ("Honest accuracy");
* recall per decision: of the cases that should get it, how many did
  ("Caught"); precision: of the times it was chosen, how often it was right
  ("Right when chosen"); F1 combines the two ("Overall").
"""

from __future__ import annotations

from typing import Any, Final

from backend.app.domain.enums import Disposition

DECISIONS: Final[tuple[str, ...]] = tuple(d.value for d in Disposition)
"""Closed set of decisions, in display order."""

ERROR_BUCKET: Final = "error"
"""Confusion column for cases that failed or produced no usable decision."""

MULE_LABEL: Final = "mule"
"""Ground-truth label of a planted mule account."""

Matrix = dict[str, dict[str, int]]


def _bucket(result: dict[str, Any]) -> str:
    """Return the confusion column a result lands in.

    A failed case, or one without a usable decision, goes to ``error``; hiding
    it would make the run look better than it was.
    """
    predicted = result.get("predicted")
    if result.get("error") is not None or predicted not in DECISIONS:
        return ERROR_BUCKET
    return str(predicted)


def confusion_matrix(results: list[dict[str, Any]]) -> Matrix:
    """Count results by expected decision (row) and chosen decision (column).

    Args:
        results: Per-case eval results with ``expected``, ``predicted``, ``error``.

    Returns:
        ``{expected: {close, escalate, str_draft, error: count}}``. A result
        whose ``expected`` is not a known decision is skipped; it cannot be
        placed in any row.
    """
    columns = (*DECISIONS, ERROR_BUCKET)
    matrix: Matrix = {e: dict.fromkeys(columns, 0) for e in DECISIONS}
    for r in results:
        expected = r.get("expected")
        if expected in matrix:
            matrix[expected][_bucket(r)] += 1
    return matrix


def decision_scores(matrix: Matrix) -> dict[str, dict[str, float | int | None]]:
    """Score each decision from the confusion matrix.

    A value that cannot be computed (nothing expected, nothing chosen) is
    ``None`` rather than 0, so "no cases" is not shown as "0% right". Failed
    cases count against recall: a case that should have been an STR draft but
    crashed was not caught.

    Returns:
        ``{decision: {support, chosen, precision, recall, f1}}`` where
        ``support`` is cases expected to get it and ``chosen`` is how often the
        system chose it.
    """
    scores: dict[str, dict[str, float | int | None]] = {}
    for d in DECISIONS:
        support = sum(matrix[d].values())
        chosen = sum(matrix[e][d] for e in DECISIONS)
        hits = matrix[d][d]
        scores[d] = {
            "support": support,
            "chosen": chosen,
            "precision": hits / chosen if chosen else None,
            "recall": hits / support if support else None,
            # 2*TP / (cases expected + times chosen) equals the harmonic mean of the two.
            "f1": 2 * hits / (support + chosen) if support + chosen else None,
        }
    return scores


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def outcome_summary(results: list[dict[str, Any]], total: int) -> dict[str, Any]:
    """Summarise decision quality for one eval run.

    Args:
        results: Per-case results saved so far (failed ones included).
        total: Number of cases selected for the run.

    Returns:
        Counts (``total``, ``evaluated``, ``errors``, ``pending``, ``correct``),
        the three accuracy numbers (``completion_rate``, ``accuracy`` which is
        completed accuracy, ``strict_accuracy``), ``mules_closed``, the
        ``confusion`` matrix, ``per_class`` scores, ``macro_f1`` and
        ``balanced_accuracy``. The last two average only decisions that had
        cases, so an absent decision does not drag them down.
    """
    finished = [r for r in results if r.get("error") is None]
    correct = sum(1 for r in finished if r.get("correct"))
    matrix = confusion_matrix(results)
    per_class = decision_scores(matrix)
    expected_classes = [s for s in per_class.values() if s["support"]]
    return {
        "total": total,
        "evaluated": len(finished),
        "errors": len(results) - len(finished),
        "pending": max(total - len(results), 0),
        "correct": correct,
        "completion_rate": len(finished) / total if total else 0.0,
        "accuracy": correct / len(finished) if finished else 0.0,
        "strict_accuracy": correct / total if total else 0.0,
        "mules_closed": sum(
            1
            for r in finished
            if r.get("label") == MULE_LABEL and r.get("predicted") == Disposition.CLOSE.value
        ),
        "confusion": matrix,
        "per_class": per_class,
        "macro_f1": _mean([float(s["f1"] or 0.0) for s in expected_classes]),
        "balanced_accuracy": _mean([float(s["recall"] or 0.0) for s in expected_classes]),
    }

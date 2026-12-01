"""Unit tests for pausing between eval cases, and for the ``--pause-seconds`` argument."""

from __future__ import annotations

import argparse
from typing import Any

import pytest

from evals.cli import _non_negative_seconds
from evals.pacing import run_paced

pytestmark = pytest.mark.unit


class _Recorder:
    """Records the order of sleeps and processed items."""

    def __init__(self) -> None:
        self.events: list[str] = []
        self.waits: list[float] = []

    async def sleep(self, seconds: float) -> None:
        self.events.append(f"sleep {seconds:g}")

    async def process(self, item: str) -> None:
        self.events.append(item)

    def on_wait(self, seconds: float) -> None:
        self.waits.append(seconds)


async def _run(items: list[str], pause: float, no_model: frozenset[str] = frozenset()) -> _Recorder:
    rec = _Recorder()
    await run_paced(
        items, makes_model_calls=lambda i: i not in no_model, process=rec.process,
        pause_seconds=pause, sleep=rec.sleep, on_wait=rec.on_wait,
    )  # fmt: skip
    return rec


async def test_pauses_between_cases_but_not_before_first_or_after_last() -> None:
    rec = await _run(["a", "b", "c"], 45)
    assert rec.events == ["a", "sleep 45", "b", "sleep 45", "c"]
    assert rec.waits == [45, 45]


async def test_no_pause_when_zero() -> None:
    rec = await _run(["a", "b", "c"], 0)
    assert rec.events == ["a", "b", "c"]
    assert rec.waits == []


async def test_single_case_never_waits() -> None:
    rec = await _run(["a"], 45)
    assert rec.events == ["a"]
    assert rec.waits == []


async def test_no_items_does_nothing() -> None:
    rec = await _run([], 45)
    assert rec.events == []


async def test_cases_without_model_calls_cause_no_wait() -> None:
    # "x" has no case, so it costs no tokens: no wait before it or because of it.
    rec = await _run(["x", "a", "x", "b", "x"], 30, no_model=frozenset({"x"}))
    assert rec.events == ["x", "a", "x", "sleep 30", "b", "x"]
    assert rec.waits == [30]


async def test_only_skipped_cases_never_wait() -> None:
    rec = await _run(["x", "x"], 30, no_model=frozenset({"x"}))
    assert rec.waits == []


async def test_negative_pause_is_rejected() -> None:
    with pytest.raises(ValueError, match="negative"):
        await _run(["a", "b"], -1)


async def test_works_without_on_wait_callback() -> None:
    rec = _Recorder()
    await run_paced(
        ["a", "b"],
        makes_model_calls=lambda _: True,
        process=rec.process,
        pause_seconds=5,
        sleep=rec.sleep,
    )
    assert rec.events == ["a", "sleep 5", "b"]


class _FakeCases:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self._rows = rows

    def find(self, *_: object) -> _FakeCases:
        return self

    def __aiter__(self) -> _FakeCases:
        self._it = iter(self._rows)
        return self

    async def __anext__(self) -> dict[str, str]:
        try:
            return next(self._it)
        except StopIteration:
            raise StopAsyncIteration from None


class _FakeEvals:
    def __init__(self) -> None:
        self.saved: list[dict[str, object]] = []

    async def save_result(self, result: dict[str, object]) -> None:
        self.saved.append(result)

    async def results(self, run_id: str) -> list[dict[str, object]]:
        return self.saved


async def test_harness_pauses_only_between_cases_that_call_the_models() -> None:
    """A: has a case, B: already scored (--resume), C: no case, D: has a case, E: has a case."""
    from types import SimpleNamespace

    from evals.harness import EvalHarness

    rec = _Recorder()
    evals = _FakeEvals()
    cases = _FakeCases([{"account_id": f"ACC-{k}", "_id": f"CASE-{k}"} for k in "ABDE"])
    app = SimpleNamespace(
        evals=evals, deps=SimpleNamespace(clock=SimpleNamespace(now=lambda: None))
    )
    harness: Any = EvalHarness.__new__(EvalHarness)
    harness._app, harness._db = app, {"cases": cases}
    harness._truth = [
        {
            "account_id": f"ACC-{k}",
            "scenario_type": "s",
            "label": "l",
            "expected_disposition": "close",
        }
        for k in "ABCDE"
    ]

    async def fake_one(run_id: str, gt: dict[str, str], case_id: str) -> dict[str, object]:
        rec.events.append(f"ran {case_id}")
        return {"case_id": case_id, "account_id": gt["account_id"]}

    harness._one = fake_one
    await harness.evaluate(
        "EVAL-1",
        {"CASE-B"},
        lambda r: rec.events.append(f"saved {r['account_id']}"),
        45,
        rec.on_wait,
        sleep=rec.sleep,
    )

    assert rec.events == [
        "ran CASE-A", "saved ACC-A",
        "saved ACC-C",  # no case: saved with an error, no model call, no wait
        "sleep 45", "ran CASE-D", "saved ACC-D",
        "sleep 45", "ran CASE-E", "saved ACC-E",
    ]  # fmt: skip
    assert rec.waits == [45, 45]


@pytest.mark.parametrize(("text", "expected"), [("0", 0.0), ("45", 45.0), ("2.5", 2.5)])
def test_cli_accepts_non_negative_numbers(text: str, expected: float) -> None:
    assert _non_negative_seconds(text) == expected


@pytest.mark.parametrize("text", ["-1", "-0.5", "abc", "nan", "inf"])
def test_cli_rejects_bad_values(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        _non_negative_seconds(text)

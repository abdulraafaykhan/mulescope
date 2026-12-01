"""Unit tests for choosing which planted cases an eval run covers."""

from __future__ import annotations

from typing import Any

import pytest

from evals.selection import select_cases

pytestmark = pytest.mark.unit


def _truth() -> list[dict[str, Any]]:
    rows = [
        ("mule.classic", "ACC-1"), ("mule.classic", "ACC-2"), ("mule.cashout", "ACC-3"),
        ("seller.shop", "ACC-4"), ("seller.shop", "ACC-5"), ("group.society_fund", "ACC-6"),
    ]  # fmt: skip
    return [{"scenario_type": s, "account_id": a} for s, a in rows]


def _ids(rows: list[dict[str, Any]]) -> list[str]:
    return [r["account_id"] for r in rows]


def test_no_options_keeps_every_case_in_order() -> None:
    assert _ids(select_cases(_truth())) == ["ACC-1", "ACC-2", "ACC-3", "ACC-4", "ACC-5", "ACC-6"]


def test_a_scenario_type_keeps_only_that_type() -> None:
    assert _ids(select_cases(_truth(), ["mule.cashout"])) == ["ACC-3"]


def test_a_family_keeps_every_type_in_it() -> None:
    assert _ids(select_cases(_truth(), ["mule"])) == ["ACC-1", "ACC-2", "ACC-3"]


def test_several_scenarios_can_be_mixed() -> None:
    chosen = select_cases(_truth(), ["mule.classic", "group"])
    assert _ids(chosen) == ["ACC-1", "ACC-2", "ACC-6"]


def test_one_per_scenario_type_takes_the_first_of_each() -> None:
    assert _ids(select_cases(_truth(), per_scenario=1)) == ["ACC-1", "ACC-3", "ACC-4", "ACC-6"]


def test_options_combine_and_limit_applies_last() -> None:
    chosen = select_cases(_truth(), ["mule", "seller"], per_scenario=1, limit=2)
    assert _ids(chosen) == ["ACC-1", "ACC-3"]


def test_an_unknown_scenario_selects_nothing() -> None:
    assert select_cases(_truth(), ["nonsense"]) == []


def test_the_input_is_not_changed() -> None:
    truth = _truth()
    select_cases(truth, ["mule"], per_scenario=1, limit=1)
    assert len(truth) == 6

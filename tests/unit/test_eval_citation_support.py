"""Unit tests for citation support: does the cited evidence back a sentence?

Evidence is hand-made so each case shows one thing: right evidence, wrong
evidence, a wrong amount, a fake id, rounding, and a sentence with no hard fact.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from evals.citation_support import (
    ClaimVerdict,
    DeterministicSupportChecker,
    Verdict,
    check_report,
    split_claims,
    support_counts,
    support_summary,
)
from evals.claim_facts import FactKind, ReportContext, extract_facts

pytestmark = pytest.mark.unit

EPSILON = 1e-6
POLICY_SECTIONS = ["Risk score", "Recommended disposition and actions"]
CONTEXT = ReportContext(dates=frozenset({"2026-10-18", "2026-11-01"}), masked_account="XXXX9767")


def _evidence(number: int, statement: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"id": f"EVD-{number:06d}", "statement": statement, "data": data or {}}


FAN_IN = _evidence(
    1,
    "38 senders paid ₹6,21,132 in 43 credits; "
    "97% had no dealings with the account in the prior 90 days.",
)
AGE = _evidence(
    2,
    "The account was 162 days old at the start of the window "
    "and had been inactive for 1 days before it.",
)
INFLOW = _evidence(3, "Total credits in the window.", {"value": 621131.7})
OUTFLOW = _evidence(4, "Total debits in the window.", {"value": 631117.0})
EXIT = _evidence(
    5, "Median exit speed.", {"median_exit_minutes": 36.5, "pass_through_ratio": 0.9999}
)
RATIO = _evidence(
    6, "Share of senders with no earlier dealings.", {"unrelated_sender_ratio": 0.9737}
)
TURNOVER = _evidence(7, "Turnover against what was declared.", {"turnover_multiple": 38.54})
OVERLAP = _evidence(
    8,
    "Other accounts got money from the same senders.",
    {"accounts": [{"account_id": "ACC-981896", "shared": 25}]},
)


async def _check(
    sentence: str, *cited: dict[str, Any], context: ReportContext = CONTEXT
) -> ClaimVerdict:
    return await DeterministicSupportChecker(EPSILON).check(sentence, list(cited), context)


# --- fact extraction --------------------------------------------------------------


def test_facts_are_found_and_citations_are_not_mistaken_for_numbers() -> None:
    facts = extract_facts(FAN_IN["statement"] + " [EVD-000380]")
    found = [(f.kind, f.value) for f in facts]
    assert (FactKind.AMOUNT, 621132.0) in found  # Indian grouping: ₹6,21,132
    assert (FactKind.PERCENT, 97.0) in found
    numbers = {(FactKind.NUMBER, 38.0), (FactKind.NUMBER, 43.0), (FactKind.NUMBER, 90.0)}
    assert numbers <= set(found)
    # The amount is one fact; its digits are not also bare numbers, and the citation id is ignored.
    assert not any(f.value in (6.0, 21.0, 132.0, 380.0) for f in facts)


def test_dates_account_numbers_and_ids_are_facts() -> None:
    facts = extract_facts(
        "Account XXXX9767 and ACC-981896 were active from 18 Oct 2026 until 2026-11-01."
    )
    kinds = {f.kind: f.value for f in facts}
    assert kinds[FactKind.MASKED_ACCOUNT] == "XXXX9767"
    assert kinds[FactKind.ID] == "ACC-981896"
    assert {f.value for f in facts if f.kind is FactKind.DATE} == {"2026-10-18", "2026-11-01"}


# --- the checker ------------------------------------------------------------------


async def test_a_sentence_copied_from_its_evidence_is_supported() -> None:
    verdict = await _check(f"{FAN_IN['statement']} [EVD-000001]", FAN_IN)
    assert verdict.verdict is Verdict.SUPPORTED
    assert verdict.cited_ids == ("EVD-000001",)


async def test_right_numbers_cited_to_the_wrong_evidence_are_unsupported() -> None:
    # The example from the plan: a sender count cited to an account-age item.
    verdict = await _check("38 senders paid ₹6,21,132 into the account. [EVD-000002]", AGE)
    assert verdict.verdict is Verdict.UNSUPPORTED
    assert "38" in verdict.reason and "₹6,21,132" in verdict.reason


async def test_a_made_up_number_is_unsupported() -> None:
    verdict = await _check("18 senders paid ₹6,21,132 into the account. [EVD-000001]", FAN_IN)
    assert verdict.verdict is Verdict.UNSUPPORTED
    assert verdict.reason == "not in the cited evidence: 18"


async def test_a_shown_amount_matches_when_the_stored_value_rounds_to_it() -> None:
    assert (
        await _check("Credits came to ₹6,21,132. [EVD-000003]", INFLOW)
    ).verdict is Verdict.SUPPORTED  # 621131.7
    assert (
        await _check("Credits came to ₹6,21,133. [EVD-000003]", INFLOW)
    ).verdict is Verdict.UNSUPPORTED  # 1.3 away


async def test_minutes_round_to_the_precision_shown() -> None:
    assert (
        await _check("Money left a median of 36 minutes after it arrived. [EVD-000005]", EXIT)
    ).verdict is Verdict.SUPPORTED
    assert (
        await _check("Money left a median of 40 minutes after it arrived. [EVD-000005]", EXIT)
    ).verdict is Verdict.UNSUPPORTED


async def test_a_percentage_matches_a_stored_fraction() -> None:
    assert (
        await _check("97% of senders had no earlier dealings. [EVD-000006]", RATIO)
    ).verdict is Verdict.SUPPORTED  # 0.9737
    assert (
        await _check("92% of senders had no earlier dealings. [EVD-000006]", RATIO)
    ).verdict is Verdict.UNSUPPORTED


async def test_decimals_shown_set_how_close_the_match_must_be() -> None:
    assert (
        await _check("That is 38.5 times the declared turnover. [EVD-000007]", TURNOVER)
    ).verdict is Verdict.SUPPORTED  # 38.54
    assert (
        await _check("That is 38.6 times the declared turnover. [EVD-000007]", TURNOVER)
    ).verdict is Verdict.UNSUPPORTED


async def test_facts_may_come_from_any_of_the_cited_items() -> None:
    sentence = "Received ₹6,21,132 and sent ₹6,31,117. [EVD-000003][EVD-000004]"
    assert (await _check(sentence, INFLOW, OUTFLOW)).verdict is Verdict.SUPPORTED
    # Citing only one of the two leaves the other amount unbacked.
    assert (await _check(sentence, INFLOW)).verdict is Verdict.UNSUPPORTED


async def test_a_sentence_with_no_hard_fact_cannot_be_checked() -> None:
    verdict = await _check("The activity looks unusual for this customer. [EVD-000001]", FAN_IN)
    assert verdict.verdict is Verdict.NOT_CHECKABLE


async def test_dates_must_be_the_case_window() -> None:
    ok = await _check("Activity ran between 18 Oct 2026 and 01 November 2026. [EVD-000001]", FAN_IN)
    assert ok.verdict is Verdict.SUPPORTED
    other = await _check("Activity ran on 20 Oct 2026. [EVD-000001]", FAN_IN)
    assert other.verdict is Verdict.UNSUPPORTED


async def test_masked_account_must_be_the_case_account() -> None:
    assert (
        await _check("Account XXXX9767 received funds. [EVD-000001]", FAN_IN)
    ).verdict is Verdict.SUPPORTED
    assert (
        await _check("Account XXXX1111 received funds. [EVD-000001]", FAN_IN)
    ).verdict is Verdict.UNSUPPORTED


async def test_account_ids_must_appear_in_the_cited_evidence() -> None:
    assert (
        await _check("Money also reached ACC-981896. [EVD-000008]", OVERLAP)
    ).verdict is Verdict.SUPPORTED
    assert (
        await _check("Money also reached ACC-000000. [EVD-000008]", OVERLAP)
    ).verdict is Verdict.UNSUPPORTED


# --- wording an AI writer produces (found in the first live run) -------------------

SCORED = ReportContext(
    dates=frozenset({"2026-10-17", "2026-10-31"}),
    masked_account="XXXX0045",
    numbers=frozenset({72.0, 100.0}),
)
EXIT_47 = _evidence(
    9, "Money left a median of 47 minutes after it arrived.", {"median_exit_minutes": 2669.0}
)
BENEFICIARIES = _evidence(
    10, "₹3,18,930 went out; top beneficiaries were Harish Sarin (₹1,81,900, 25 transfers)."
)


def test_a_thousands_separator_is_one_number_not_two() -> None:
    values = [
        f.value
        for f in extract_facts("The account was 1,101 days old and left after 2,669 minutes.")
    ]
    assert values == [1101.0, 2669.0]


def test_two_numbers_in_a_list_stay_two_numbers() -> None:
    assert [f.value for f in extract_facts("Counts were 10, 20 and 30.")] == [10.0, 20.0, 30.0]


def test_a_comma_after_an_amount_is_not_part_of_it() -> None:
    facts = extract_facts("Harish Sarin (₹1,81,900, 25 transfers)")
    assert [(f.kind, f.value) for f in facts] == [
        (FactKind.AMOUNT, 181900.0),
        (FactKind.NUMBER, 25.0),
    ]


def test_a_date_written_without_spaces_is_still_a_date() -> None:
    facts = extract_facts("Activity occurred between 17Oct2026 and 31 October 2026.")
    assert {f.value for f in facts if f.kind is FactKind.DATE} == {"2026-10-17", "2026-10-31"}


def test_account_ending_names_the_masked_account() -> None:
    (fact,) = extract_facts("Customer Bhavani, account ending 0045, is a delivery partner.")
    assert (fact.kind, fact.value) == (FactKind.MASKED_ACCOUNT, "XXXX0045")


async def test_a_number_with_a_thousands_separator_matches_the_evidence() -> None:
    sentence = "Money left a median of 2,669 minutes after it arrived. [EVD-000009]"
    assert (await _check(sentence, EXIT_47)).verdict is Verdict.SUPPORTED
    wrong = "Money left a median of 2,670 minutes after it arrived. [EVD-000009]"
    assert (await _check(wrong, EXIT_47)).verdict is Verdict.UNSUPPORTED


async def test_account_ending_must_be_the_case_account() -> None:
    ok = await _check("Customer X, account ending 0045. [EVD-000001]", FAN_IN, context=SCORED)
    assert ok.verdict is Verdict.SUPPORTED
    bad = await _check("Customer X, account ending 9999. [EVD-000001]", FAN_IN, context=SCORED)
    assert bad.verdict is Verdict.UNSUPPORTED


async def test_the_case_score_and_its_scale_are_known_to_the_checker() -> None:
    sentence = "The case was scored 72 out of 100. [EVD-000001]"
    assert (await _check(sentence, FAN_IN, context=SCORED)).verdict is Verdict.SUPPORTED
    wrong = "The case was scored 81 out of 100. [EVD-000001]"
    assert (await _check(wrong, FAN_IN, context=SCORED)).verdict is Verdict.UNSUPPORTED


async def test_the_case_figures_do_not_excuse_a_percentage_or_an_amount() -> None:
    # 100 is the score scale, but "100%" or "₹100" must still be in the cited evidence.
    pct = await _check(
        "All of the money left within a day (100%). [EVD-000001]", FAN_IN, context=SCORED
    )
    assert pct.verdict is Verdict.UNSUPPORTED
    amount = await _check("The account sent out ₹100. [EVD-000001]", FAN_IN, context=SCORED)
    assert amount.verdict is Verdict.UNSUPPORTED


async def test_a_made_up_beneficiary_amount_is_still_caught() -> None:
    wrong = "The money went to Harish Sarin (₹1,99,999, 25 transfers). [EVD-000010]"
    verdict = await _check(wrong, BENEFICIARIES)
    assert verdict.verdict is Verdict.UNSUPPORTED
    assert verdict.reason == "not in the cited evidence: ₹1,99,999"


# --- splitting and the per-report flow --------------------------------------------

LEDGER: dict[str, Mapping[str, Any]] = {e["id"]: e for e in (FAN_IN, EXIT)}
REPORT = {
    "summary_md": "\n".join(
        [
            "## Executive summary",
            "Money left a median of 36 minutes after it arrived; 100% of it went out. [EVD-000005]",
            "Something happened on this account and no evidence is attached to this sentence.",
            "This sentence cites an id that was never in the ledger of this run. [EVD-999999]",
            "### Flow pattern",
            "## Risk score",
            "The deterministic policy scored the case 68 out of 100 from 6 signals. [EVD-000001]",
            "## Recommended disposition and actions",
            "Recommended disposition: **STR DRAFT**. Score 68 is over the line. [EVD-000001]",
        ]
    ),
    "str_narrative_md": (
        "## STR narrative\n**Who:** Someone, holder of account XXXX9767 at our bank. [EVD-000001]"
    ),
}


class _StubChecker:
    """Stands in for any other judge (an LLM, say); records what reached it."""

    def __init__(self) -> None:
        self.seen: list[str] = []

    async def check(
        self, sentence: str, cited: Sequence[Mapping[str, Any]], context: ReportContext
    ) -> ClaimVerdict:
        self.seen.append(sentence)
        return ClaimVerdict(sentence, tuple(str(c["id"]) for c in cited), Verdict.SUPPORTED)


def test_code_written_sections_are_tagged_and_sub_headings_do_not_change_the_section() -> None:
    split = split_claims(str(REPORT["summary_md"]), POLICY_SECTIONS)
    assert [is_policy for _, is_policy in split] == [False, False, False, True, True]


async def test_structural_problems_are_decided_before_the_checker_is_asked() -> None:
    stub = _StubChecker()
    verdicts = await check_report(REPORT, LEDGER, CONTEXT, stub, POLICY_SECTIONS)
    by_kind = [v.verdict for v in verdicts]
    assert by_kind == [
        Verdict.SUPPORTED,
        Verdict.UNSUPPORTED,
        Verdict.UNSUPPORTED,
        Verdict.POLICY,
        Verdict.POLICY,
        Verdict.SUPPORTED,
    ]
    assert verdicts[1].reason == "has no citation"
    assert "EVD-999999" in verdicts[2].reason
    # Only the two sentences with real citations reached the checker (the swap point).
    assert len(stub.seen) == 2


def test_per_case_counts_and_examples() -> None:
    verdicts = [
        ClaimVerdict("a" * 60 + " [EVD-000001]", ("EVD-000001",), Verdict.SUPPORTED),
        ClaimVerdict(
            "b" * 300 + " [EVD-000002]",
            ("EVD-000002",),
            Verdict.UNSUPPORTED,
            "not in the cited evidence: 18",
        ),
        ClaimVerdict("c" * 60, (), Verdict.UNSUPPORTED, "has no citation"),
        ClaimVerdict("d" * 60, (), Verdict.NOT_CHECKABLE),
        ClaimVerdict("e" * 60, (), Verdict.POLICY),
    ]
    out = support_counts(verdicts, max_examples=1)
    assert (out["claims_total"], out["claims_policy"], out["claims_supported"]) == (5, 1, 1)
    assert (out["claims_unsupported"], out["claims_not_checkable"]) == (2, 1)
    (example,) = out["claims_unsupported_examples"]  # capped at max_examples
    assert example["cited"] == ["EVD-000002"]
    assert "EVD-" not in example["sentence"]  # citation tags are stripped
    assert len(example["sentence"]) <= 220


def _case(
    total: int,
    policy: int,
    supported: int,
    unsupported: int,
    uncheckable: int,
    error: str | None = None,
) -> dict[str, Any]:
    return {
        "error": error,
        "claims_total": total,
        "claims_policy": policy,
        "claims_supported": supported,
        "claims_unsupported": unsupported,
        "claims_not_checkable": uncheckable,
    }


def test_run_summary_reports_the_rate_with_how_much_was_checked() -> None:
    results = [
        _case(10, 4, 5, 1, 0),
        _case(8, 3, 3, 0, 2),
        _case(99, 0, 99, 0, 0, error="boom"),  # failed case: left out
        {"error": None},  # saved before this check existed: left out
    ]
    out = support_summary(results)
    # checked = supported + unsupported = 8 + 1; narrated sentences = 18 - 7 = 11
    assert (out["claims_total"], out["claims_policy"], out["claims_checked"]) == (18, 7, 9)
    assert out["claim_support_rate"] == pytest.approx(8 / 9)
    assert out["claim_checked_share"] == pytest.approx(9 / 11)


def test_run_summary_with_nothing_to_check() -> None:
    out = support_summary([_case(5, 5, 0, 0, 0)])
    assert out["claim_support_rate"] is None
    assert out["claim_checked_share"] is None
    assert support_summary([])["claim_support_rate"] is None

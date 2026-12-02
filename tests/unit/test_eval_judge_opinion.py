"""Unit tests for the judge's second opinion on a run: which sentences are judged, how the two
checks agree, and the saved summary. A fake judge stands in for the network."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from backend.app.core.evals_config import load_evals_config
from backend.app.core.settings import CONFIG_DIR
from evals.citation_support import ClaimVerdict, Verdict
from evals.judge_opinion import (
    Agreement,
    SentenceJob,
    agreement_of,
    case_facts_item,
    fingerprint,
    jobs_for_case,
    judge_jobs,
    sentence_record,
    summarise_opinion,
)
from evals.judge_port import JudgeUnavailable, SupportJudgement, Zone, zone_of

pytestmark = pytest.mark.unit

CFG = load_evals_config(CONFIG_DIR).judge
LEDGER = {
    "EVD-000001": {"id": "EVD-000001", "statement": "38 senders paid in.", "data": {}},
    "EVD-000002": {"id": "EVD-000002", "statement": "Money left in 36 minutes.", "data": {}},
}


def _answer(p: float) -> SupportJudgement:
    other = (1 - p) / 2
    return SupportJudgement(p, other, other, 0.9, 0.9, zone_of(p, 0.85, 0.85), 100, 500)


def _verdict(
    kind: Verdict, ids: tuple[str, ...] = ("EVD-000001",), reason: str = ""
) -> ClaimVerdict:
    return ClaimVerdict("38 senders paid in. [EVD-000001]", ids, kind, reason)


def _job(kind: Verdict, text: str = "a") -> SentenceJob:
    v = ClaimVerdict(f"{text} [EVD-000001]", ("EVD-000001",), kind, "reason")
    return SentenceJob("CASE-1", v, (LEDGER["EVD-000001"],))


class _Fake:
    """Answers by sentence text; unavailable for the ones it is told to fail on."""

    def __init__(self, p: Mapping[str, float], down: set[str] | None = None) -> None:
        self._p, self._down = p, down or set()

    async def judge(self, claim: str, evidence: Sequence[Mapping[str, Any]]) -> SupportJudgement:
        text = claim.split(" [")[0]
        if text in self._down:
            raise JudgeUnavailable("down")
        return _answer(self._p.get(text, 0.99))


# --- which sentences are judged -----------------------------------------------


def test_only_sentences_with_real_evidence_are_judged() -> None:
    verdicts = [
        _verdict(Verdict.SUPPORTED),
        _verdict(Verdict.POLICY),
        ClaimVerdict("no citation here at all", (), Verdict.UNSUPPORTED, "has no citation"),
        ClaimVerdict("x [EVD-999999]", ("EVD-999999",), Verdict.UNSUPPORTED, "not in this run"),
        _verdict(Verdict.NOT_CHECKABLE, ("EVD-000001", "EVD-000002")),
    ]
    jobs = jobs_for_case("CASE-1", verdicts, LEDGER)
    assert len(jobs) == 2
    assert [e["id"] for e in jobs[1].evidence] == ["EVD-000001", "EVD-000002"]


# --- how the two checks agree -------------------------------------------------


@pytest.mark.parametrize(
    ("rule", "p", "expected"),
    [
        (Verdict.SUPPORTED, 0.99, Agreement.BOTH_OK),
        (Verdict.SUPPORTED, 0.30, Agreement.JUDGE_ONLY_FLAGS),
        (Verdict.UNSUPPORTED, 0.05, Agreement.BOTH_FLAG),
        (Verdict.UNSUPPORTED, 0.99, Agreement.RULE_ONLY_FLAGS),
        (Verdict.NOT_CHECKABLE, 0.99, Agreement.UNCHECKED_BACKED),
        (Verdict.NOT_CHECKABLE, 0.05, Agreement.UNCHECKED_FLAGGED),
    ],
)
def test_agreement(rule: Verdict, p: float, expected: Agreement) -> None:
    assert agreement_of(rule, _answer(p)) is expected


def test_no_answer_is_unavailable() -> None:
    assert agreement_of(Verdict.SUPPORTED, None) is Agreement.UNAVAILABLE


# --- the saved summary --------------------------------------------------------


async def test_summary_counts_keeps_only_the_interesting_and_never_hides_unavailable() -> None:
    jobs = [
        _job(Verdict.SUPPORTED, "fine"),
        _job(Verdict.SUPPORTED, "judge doubts"),
        _job(Verdict.UNSUPPORTED, "both flag"),
        _job(Verdict.NOT_CHECKABLE, "unchecked ok"),
        _job(Verdict.NOT_CHECKABLE, "unchecked doubted"),
        _job(Verdict.SUPPORTED, "no answer"),
    ]
    judge = _Fake(
        {"judge doubts": 0.3, "both flag": 0.05, "unchecked doubted": 0.05}, down={"no answer"}
    )
    summary = summarise_opinion(await judge_jobs(judge, jobs), CFG)
    a = summary["agreements"]
    assert (a["both_ok"], a["judge_only_flags"], a["both_flag"]) == (1, 1, 1)
    assert (a["unchecked_backed"], a["unchecked_flagged"], a["unavailable"]) == (1, 1, 1)
    assert summary["sentences"] == 6
    assert summary["answered"] == 5
    assert summary["both_checked"] == 3
    assert summary["agreement_rate"] == pytest.approx(2 / 3)
    kept = {i["agreement"] for i in summary["items"]}
    assert kept == {"judge_only_flags", "both_flag", "unchecked_flagged", "unavailable"}
    assert summary["speed"]["calls"] == 5


async def test_a_record_shows_both_verdicts_the_evidence_and_a_why() -> None:
    outcomes = await judge_jobs(_Fake({"a": 0.3}), [_job(Verdict.SUPPORTED, "a")])
    record = sentence_record(outcomes[0], CFG)
    assert record["rule_based"] == "supported"
    assert record["zone"] == Zone.REVIEW.value
    assert record["evidence"] == ["38 senders paid in."]
    assert "EVD-" not in record["sentence"]
    assert "only the judge doubts it" in record["why"]


def test_the_fingerprint_names_the_sentences_asked() -> None:
    jobs = [_job(Verdict.SUPPORTED, "a"), _job(Verdict.SUPPORTED, "b")]
    assert fingerprint(jobs) == fingerprint(list(jobs))
    assert fingerprint(jobs) != fingerprint(jobs[:1])


# --- the case's own facts -------------------------------------------------------


def test_case_facts_item_states_the_window_account_and_score() -> None:
    item = case_facts_item(["2026-11-01", "2026-10-18"], "XXXX9767", 72.0, 100)
    assert item is not None
    text = item["statement"]
    assert "18 Oct 2026 to 01 Nov 2026" in text
    assert "XXXX9767" in text
    assert "72 out of 100" in text


def test_case_facts_item_is_none_when_the_case_has_nothing() -> None:
    assert case_facts_item([], None, None, 100) is None


def test_the_case_facts_are_added_to_every_sentence_that_is_judged() -> None:
    facts = case_facts_item(["2026-10-18"], None, None, 100)
    jobs = jobs_for_case("CASE-1", [_verdict(Verdict.SUPPORTED)], LEDGER, facts)
    assert [e["id"] for e in jobs[0].evidence] == ["EVD-000001", "CASE-FACTS"]
    assert jobs_for_case("CASE-1", [_verdict(Verdict.SUPPORTED)], LEDGER)[0].evidence == (
        LEDGER["EVD-000001"],
    )

"""The judge's second opinion on the sentences of a finished eval run. Pure, no database.

For every narrated report sentence that cites real evidence, the judge says whether that
evidence backs it, and we set its verdict beside what the rule-based check said. The two
can agree or differ in a handful of ways (``Agreement``); the differences are where a
reader learns something, so only those are kept as full records. Sentences both checks are
happy with are only counted, which keeps the saved file small.

Code-written lines (score, typologies, actions) and sentences with no citation or an
unknown one have no evidence to judge and are left out, as they are in the rule-based check.
Called by ``evals/judge_run.py``.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from backend.app.core.evals_config import JudgeConfig
from evals.citation_support import ClaimVerdict, Verdict
from evals.judge_port import JudgeUnavailable, SupportJudge, SupportJudgement, Zone
from evals.judge_questions import evidence_text, strip_citations
from evals.judge_why import explain_sentence
from evals.summary import percentile

P50 = 0.5
P95 = 0.95
FINGERPRINT_CHARS = 12


class Agreement(StrEnum):
    """How the judge's verdict on a sentence relates to the rule-based check's."""

    BOTH_OK = "both_ok"
    BOTH_FLAG = "both_flag"
    JUDGE_ONLY_FLAGS = "judge_only_flags"
    RULE_ONLY_FLAGS = "rule_only_flags"
    UNCHECKED_BACKED = "unchecked_backed"
    UNCHECKED_FLAGGED = "unchecked_flagged"
    UNAVAILABLE = "unavailable"


PLAIN_ONLY = (Agreement.BOTH_OK, Agreement.UNCHECKED_BACKED)
"""Counted but not kept as a full record: nothing to learn from them."""


@dataclass(frozen=True)
class SentenceJob:
    """One sentence to judge, with the evidence it cites and the rule-based verdict."""

    case_id: str
    verdict: ClaimVerdict
    evidence: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True)
class SentenceOutcome:
    """A job with the judge's answer (``None`` when it did not answer)."""

    job: SentenceJob
    judgement: SupportJudgement | None


CASE_FACTS_ID = "CASE-FACTS"


def case_facts_item(
    dates: Sequence[str], masked_account: str | None, score: float | None, scale: int
) -> dict[str, Any] | None:
    """The case's own facts as one extra item, so the judge sees what the rule-based check sees.

    The rule-based check lets a report state the review window, the masked account number and
    the risk score without citing evidence, because they come from the case itself. The judge
    only sees the evidence a sentence cites, so without this it would flag those sentences.

    Args:
        dates: ISO dates of the review window (start and end).
        masked_account: The masked account number shown in the report.
        score: The risk score of the case, if it has one.
        scale: What the risk score is out of.

    Returns:
        An evidence-shaped item, or ``None`` when the case has none of these facts.
    """
    parts: list[str] = []
    if dates:
        shown = [date.fromisoformat(d).strftime("%d %b %Y") for d in sorted(dates)]
        parts.append(f"the review window runs from {shown[0]} to {shown[-1]}")
    if masked_account:
        parts.append(f"the account is {masked_account}")
    if score is not None:
        parts.append(f"the risk score is {score:g} out of {scale}")
    if not parts:
        return None
    statement = "Facts of the case itself, not an evidence item: " + "; ".join(parts) + "."
    return {"id": CASE_FACTS_ID, "statement": statement, "data": {}}


def jobs_for_case(
    case_id: str,
    verdicts: Sequence[ClaimVerdict],
    ledger: Mapping[str, Mapping[str, Any]],
    case_facts: Mapping[str, Any] | None = None,
) -> list[SentenceJob]:
    """The sentences of one case the judge can be asked about.

    Skips code-written lines and any sentence with no real evidence to judge it against.
    ``case_facts`` is added to every sentence's evidence when given.
    """
    jobs: list[SentenceJob] = []
    for v in verdicts:
        if v.verdict is Verdict.POLICY or not v.cited_ids:
            continue
        if any(i not in ledger for i in v.cited_ids):
            continue
        evidence = tuple(ledger[i] for i in v.cited_ids)
        jobs.append(SentenceJob(case_id, v, (*evidence, case_facts) if case_facts else evidence))
    return jobs


def agreement_of(rule: Verdict, judgement: SupportJudgement | None) -> Agreement:
    """Say how the judge's answer relates to the rule-based verdict."""
    if judgement is None:
        return Agreement.UNAVAILABLE
    flagged = judgement.zone is not Zone.BACKED
    if rule is Verdict.NOT_CHECKABLE:
        return Agreement.UNCHECKED_FLAGGED if flagged else Agreement.UNCHECKED_BACKED
    if rule is Verdict.UNSUPPORTED:
        return Agreement.BOTH_FLAG if flagged else Agreement.RULE_ONLY_FLAGS
    return Agreement.JUDGE_ONLY_FLAGS if flagged else Agreement.BOTH_OK


async def judge_jobs(judge: SupportJudge, jobs: Sequence[SentenceJob]) -> list[SentenceOutcome]:
    """Ask the judge about every job. An unavailable judge gives ``None``, not an error."""

    async def one(job: SentenceJob) -> SentenceOutcome:
        try:
            return SentenceOutcome(job, await judge.judge(job.verdict.sentence, job.evidence))
        except JudgeUnavailable:
            return SentenceOutcome(job, None)

    return list(await asyncio.gather(*(one(j) for j in jobs)))


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 4)


def sentence_record(o: SentenceOutcome, cfg: JudgeConfig) -> dict[str, Any]:
    """Everything about one sentence: the text, its evidence, both verdicts and the "why"."""
    j = o.judgement
    v = o.job.verdict
    return {
        "case": o.job.case_id,
        "sentence": strip_citations(v.sentence),
        "evidence": [evidence_text(e, cfg.data_chars) for e in o.job.evidence],
        "rule_based": v.verdict.value,
        "rule_reason": v.reason,
        "agreement": agreement_of(v.verdict, j).value,
        "zone": None if j is None else j.zone.value,
        "p_supports": _round(None if j is None else j.p_supports),
        "p_contradicts": _round(None if j is None else j.p_contradicts),
        "p_says_nothing": _round(None if j is None else j.p_says_nothing),
        "same_subject": _round(None if j is None else j.same_subject),
        "confidence": _round(None if j is None else j.confidence),
        "latency_ms": None if j is None else j.latency_ms,
        "why": explain_sentence(v.verdict, v.reason, j, cfg),
    }


def fingerprint(jobs: Sequence[SentenceJob]) -> str:
    """A short hash of the sentences asked, so two judges can show they saw the same ones."""
    text = "\n".join(
        f"{j.case_id}|{j.verdict.sentence}|{','.join(j.verdict.cited_ids)}" for j in jobs
    )
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]


def _speed(outcomes: Sequence[SentenceOutcome]) -> dict[str, Any]:
    answered = [o.judgement for o in outcomes if o.judgement is not None]
    latencies = [float(j.latency_ms) for j in answered]
    tokens = sum(j.tokens_in for j in answered)
    return {
        "calls": len(answered),
        "latency_ms_p50": round(percentile(latencies, P50)),
        "latency_ms_p95": round(percentile(latencies, P95)),
        "tokens_in_total": tokens,
        "tokens_in_per_call": round(tokens / len(answered)) if answered else 0,
    }


def summarise_opinion(outcomes: Sequence[SentenceOutcome], cfg: JudgeConfig) -> dict[str, Any]:
    """The numbers of one judge's second opinion, and the sentences worth reading.

    Returns:
        Counts per ``Agreement`` and per zone, how many sentences the judge was asked about
        and how many it could not answer, how often the two checks agreed, speed, a
        fingerprint of the sentences, and a full record of every sentence the two checks
        did not simply agree was fine.
    """
    agreements = Counter(agreement_of(o.job.verdict.verdict, o.judgement) for o in outcomes)
    zones = Counter(o.judgement.zone for o in outcomes if o.judgement is not None)
    answered = len(outcomes) - agreements[Agreement.UNAVAILABLE]
    agreed = agreements[Agreement.BOTH_OK] + agreements[Agreement.BOTH_FLAG]
    both_decided = (
        answered - agreements[Agreement.UNCHECKED_BACKED] - agreements[Agreement.UNCHECKED_FLAGGED]
    )
    kept = [
        o for o in outcomes if agreement_of(o.job.verdict.verdict, o.judgement) not in PLAIN_ONLY
    ]
    return {
        "sentences": len(outcomes),
        "answered": answered,
        "unavailable": agreements[Agreement.UNAVAILABLE],
        "zones": {z.value: zones[z] for z in Zone},
        "agreements": {a.value: agreements[a] for a in Agreement},
        "both_checked": both_decided,
        "agreement_rate": agreed / both_decided if both_decided else None,
        "speed": _speed(outcomes),
        "fingerprint": fingerprint([o.job for o in outcomes]),
        "items": [sentence_record(o, cfg) for o in kept],
    }

"""Citation support: does the evidence a sentence cites really back it?

The older "citation validity" number only proves an ``EVD-`` id exists. That
passes a sentence like "18 senders paid in [EVD-000007]" even when EVD-000007
is about the account's age. This module checks the facts in each sentence
against the evidence it cites. Called by ``evals/harness.py`` per case and
``evals/metrics.py`` per run.

Each report sentence gets one verdict:

* ``supported``: every checkable fact in it is in the cited evidence;
* ``unsupported``: it has no citation, cites an id that is not in this run's
  evidence, or states a fact the cited evidence does not contain;
* ``not_checkable``: it cites real evidence but holds no hard fact (a number,
  date or id), so code cannot judge it;
* ``policy``: written by the scoring code, not narrated (score, typologies,
  actions). Counted, not checked; the Critic already checks the disposition.

The checker sits behind ``ClaimSupportChecker`` so a stronger judge, for
example an LLM, can replace the deterministic one without touching the harness.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from backend.app.agents.critic import claim_lines
from evals.claim_facts import (
    CITATION,
    ReportContext,
    build_pool,
    extract_facts,
    fact_supported,
)

_EVD_ID = re.compile(r"EVD-\d{6}")
_HEADING = re.compile(r"^##\s+(?!#)(.+?)\s*$")
EXAMPLE_MAX_CHARS = 220
REASON_FACTS_MAX = 3


class Verdict(StrEnum):
    """What the check concluded about one sentence."""

    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    NOT_CHECKABLE = "not_checkable"
    POLICY = "policy"


@dataclass(frozen=True)
class ClaimVerdict:
    """The verdict for one report sentence.

    Attributes:
        sentence: The sentence as written, citations included.
        cited_ids: Evidence ids it cites, in order.
        verdict: What the check concluded.
        reason: Short plain-English reason, empty when supported.
    """

    sentence: str
    cited_ids: tuple[str, ...]
    verdict: Verdict
    reason: str = ""


class ClaimSupportChecker(Protocol):
    """Decides whether cited evidence backs one sentence.

    Implementations are interchangeable: the deterministic checker below, or
    later an LLM judge. The harness depends only on this method.
    """

    async def check(
        self, sentence: str, cited: Sequence[Mapping[str, Any]], context: ReportContext
    ) -> ClaimVerdict:
        """Return the verdict for ``sentence`` given the evidence items it cites.

        Args:
            sentence: One report sentence, citations included.
            cited: The evidence documents the sentence cites (all exist in this run).
            context: Case facts the report may state without evidence.
        """
        ...


class DeterministicSupportChecker:
    """Checks the numbers, dates and ids of a sentence against its cited evidence."""

    def __init__(self, number_epsilon: float) -> None:
        self._epsilon = number_epsilon

    async def check(
        self, sentence: str, cited: Sequence[Mapping[str, Any]], context: ReportContext
    ) -> ClaimVerdict:
        """See ``ClaimSupportChecker.check``. Never raises on odd text."""
        ids = tuple(str(c["id"]) for c in cited)
        facts = extract_facts(sentence)
        if not facts:
            return ClaimVerdict(
                sentence, ids, Verdict.NOT_CHECKABLE, "no number, date or id to check"
            )
        pool = build_pool(cited)
        missing = [f.text for f in facts if not fact_supported(f, pool, context, self._epsilon)]
        if missing:
            shown = ", ".join(missing[:REASON_FACTS_MAX])
            return ClaimVerdict(
                sentence, ids, Verdict.UNSUPPORTED, f"not in the cited evidence: {shown}"
            )
        return ClaimVerdict(sentence, ids, Verdict.SUPPORTED)


def split_claims(text: str, policy_sections: Sequence[str]) -> list[tuple[str, bool]]:
    """Split a report text into claim sentences, tagging code-written ones.

    Args:
        text: ``summary_md`` or ``str_narrative_md``.
        policy_sections: ``##`` headings whose lines the scoring code writes.

    Returns:
        ``(sentence, is_policy)`` per claim line. A line is policy text when the
        last ``##`` heading above it is one of ``policy_sections``.
    """
    out: list[tuple[str, bool]] = []
    heading = ""
    for line in text.splitlines():
        found = _HEADING.match(line.strip())
        if found:
            heading = found.group(1)
        out.extend((c, heading in policy_sections) for c in claim_lines(line))
    return out


async def check_report(
    report: Mapping[str, Any],
    ledger: Mapping[str, Mapping[str, Any]],
    context: ReportContext,
    checker: ClaimSupportChecker,
    policy_sections: Sequence[str],
) -> list[ClaimVerdict]:
    """Give every claim sentence of a report a verdict.

    The structural cases (no citation, unknown id) are decided here, the same
    for every checker; only sentences with real citations reach ``checker``.

    Args:
        report: Stored report with ``summary_md`` and ``str_narrative_md``.
        ledger: This run's evidence by id.
        context: Case facts the report may state without evidence.
        checker: The checker that judges sentences with real citations.
        policy_sections: Headings of code-written sections.
    """
    verdicts: list[ClaimVerdict] = []
    for text in (report.get("summary_md") or "", report.get("str_narrative_md") or ""):
        for sentence, is_policy in split_claims(text, policy_sections):
            ids = tuple(dict.fromkeys(_EVD_ID.findall(sentence)))
            if is_policy:
                verdicts.append(ClaimVerdict(sentence, ids, Verdict.POLICY))
            elif not ids:
                verdicts.append(ClaimVerdict(sentence, ids, Verdict.UNSUPPORTED, "has no citation"))
            elif unknown := [i for i in ids if i not in ledger]:
                shown = ", ".join(unknown[:REASON_FACTS_MAX])
                reason = f"cites evidence that is not in this run: {shown}"
                verdicts.append(ClaimVerdict(sentence, ids, Verdict.UNSUPPORTED, reason))
            else:
                verdicts.append(await checker.check(sentence, [ledger[i] for i in ids], context))
    return verdicts


def support_counts(verdicts: Sequence[ClaimVerdict], max_examples: int) -> dict[str, Any]:
    """Per-case numbers and a few unsupported examples, as stored on the result."""
    count = {v: sum(1 for c in verdicts if c.verdict is v) for v in Verdict}
    examples = [
        {
            "sentence": CITATION.sub("", c.sentence).strip()[:EXAMPLE_MAX_CHARS],
            "cited": list(c.cited_ids),
            "reason": c.reason,
        }
        for c in verdicts
        if c.verdict is Verdict.UNSUPPORTED
    ][:max_examples]
    return {
        "claims_total": len(verdicts),
        "claims_policy": count[Verdict.POLICY],
        "claims_supported": count[Verdict.SUPPORTED],
        "claims_unsupported": count[Verdict.UNSUPPORTED],
        "claims_not_checkable": count[Verdict.NOT_CHECKABLE],
        "claims_unsupported_examples": examples,
    }


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def support_summary(results: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarise citation support for a whole run (finished cases only).

    Returns:
        Totals of each verdict, ``claim_support_rate`` (supported / checked, where
        checked = supported + unsupported) and ``claim_checked_share`` (checked /
        narrated sentences, i.e. all sentences except policy text). Read the rate
        together with the share: 100% of 5 checked sentences out of 60 proves little.
        Either is ``None`` when there is nothing to divide.
    """
    scored = [r for r in results if r.get("error") is None and "claims_total" in r]
    total = sum(r["claims_total"] for r in scored)
    policy = sum(r["claims_policy"] for r in scored)
    supported = sum(r["claims_supported"] for r in scored)
    unsupported = sum(r["claims_unsupported"] for r in scored)
    uncheckable = sum(r["claims_not_checkable"] for r in scored)
    checked = supported + unsupported
    return {
        "claims_total": total,
        "claims_policy": policy,
        "claims_checked": checked,
        "claims_supported": supported,
        "claims_unsupported": unsupported,
        "claims_not_checkable": uncheckable,
        "claim_support_rate": _share(supported, checked),
        "claim_checked_share": _share(checked, total - policy),
    }

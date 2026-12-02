"""Ask the judge about every calibration sentence and mark its answers. No database, no network
of its own: the judge is passed in, so tests use a fake.

The marks:

* catch rate: of the damaged sentences, how many it flagged (not backed or review);
* false alarm rate: of the clean sentences, how many it flagged;
* the rule-based check's catch rate for each kind, for comparison;
* speed: how long answers took and how many tokens they used.

Every sentence is also kept as a record (the sentence, its evidence, our right answer and
the judge's verdict), so the saved result can be read and shown as examples. A fingerprint of
the set lets two judges prove they were marked on exactly the same sentences.
Called by ``evals/judge_calibration.py``.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from backend.app.core.evals_config import JudgeConfig
from evals.judge_damage import CalibrationItem, Kind, rule_based_supported
from evals.judge_port import JudgeUnavailable, SupportJudge, SupportJudgement, Zone
from evals.judge_questions import evidence_text, strip_citations
from evals.judge_why import explain
from evals.summary import percentile

EXAMPLES_MAX = 5
CLAIM_PREVIEW_CHARS = 160
FINGERPRINT_CHARS = 12
P50 = 0.5
P95 = 0.95
DAMAGED_KINDS = (Kind.NUMBER_CHANGED, Kind.WRONG_EVIDENCE, Kind.INVENTED_FACT)
RULE_VERDICT = {True: "supported", False: "unsupported", None: "not_checkable"}


@dataclass(frozen=True)
class Outcome:
    """One item with what the judge said (``None`` when it was unavailable)."""

    item: CalibrationItem
    judgement: SupportJudgement | None


async def judge_items(judge: SupportJudge, items: Sequence[CalibrationItem]) -> list[Outcome]:
    """Ask the judge about every item. An unavailable judge gives ``None``, not an error."""

    async def one(item: CalibrationItem) -> Outcome:
        try:
            return Outcome(item, await judge.judge(item.claim, item.evidence))
        except JudgeUnavailable:
            return Outcome(item, None)

    return list(await asyncio.gather(*(one(i) for i in items)))


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _flagged(o: Outcome) -> bool:
    return o.judgement is not None and o.judgement.zone is not Zone.BACKED


def _tally(outcomes: Sequence[Outcome]) -> dict[str, Any]:
    answered = [o for o in outcomes if o.judgement is not None]
    flagged = sum(1 for o in answered if _flagged(o))
    hard = sum(1 for o in answered if o.judgement and o.judgement.zone is Zone.NOT_BACKED)
    return {
        "items": len(outcomes),
        "answered": len(answered),
        "unavailable": len(outcomes) - len(answered),
        "flagged": flagged,
        "not_backed": hard,
        "review": flagged - hard,
        "flag_rate": _share(flagged, len(answered)),
    }


def _example(o: Outcome) -> dict[str, Any]:
    j = o.judgement
    return {
        "item": o.item.item_id,
        "kind": o.item.kind.value,
        "claim": o.item.claim[:CLAIM_PREVIEW_CHARS],
        "p_supports": None if j is None else round(j.p_supports, 4),
        "zone": None if j is None else j.zone.value,
    }


def fingerprint(items: Sequence[CalibrationItem]) -> str:
    """A short hash of the set, so two results can show they cover the same sentences."""
    text = "\n".join(
        f"{i.item_id}|{i.kind.value}|{i.claim}|{','.join(str(e.get('id')) for e in i.evidence)}"
        for i in items
    )
    return hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]


def item_record(o: Outcome, cfg: JudgeConfig, epsilon: float) -> dict[str, Any]:
    """One sentence with its evidence, what we did to it, the right answer and the verdict."""
    j = o.judgement
    item = o.item
    data_chars = cfg.data_chars
    return {
        "item": item.item_id,
        "case": item.case_id,
        "kind": item.kind.value,
        "expected_backed": item.backed,
        "claim": strip_citations(item.claim),
        "evidence": [evidence_text(e, data_chars) for e in item.evidence],
        "what_we_did": item.summary,
        "original_claim": strip_citations(item.original_claim),
        "original_evidence": [evidence_text(e, data_chars) for e in item.original_evidence],
        "why": explain(item, j, cfg),
        "rule_based": RULE_VERDICT[rule_based_supported(item.claim, item.evidence, epsilon)],
        "zone": None if j is None else j.zone.value,
        "p_supports": None if j is None else round(j.p_supports, 4),
        "p_contradicts": None if j is None else round(j.p_contradicts, 4),
        "p_says_nothing": None if j is None else round(j.p_says_nothing, 4),
        "same_subject": None if j is None else round(j.same_subject, 4),
        "confidence": None if j is None else round(j.confidence, 4),
        "latency_ms": None if j is None else j.latency_ms,
        "tokens_in": None if j is None else j.tokens_in,
    }


def _speed(outcomes: Sequence[Outcome]) -> dict[str, Any]:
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


def score_judge(
    outcomes: Sequence[Outcome], judge_cfg: JudgeConfig, epsilon: float
) -> dict[str, Any]:
    """Score the judge and compare it with the rule-based check.

    Args:
        outcomes: Every calibration item with the judge's answer.
        judge_cfg: Supplies the trust marks and the evidence size cap.
        epsilon: Number slack of the rule-based check.

    Returns:
        Per-kind tallies, the headline ``catch_rate`` and ``false_alarm_rate``, whether each
        passes its mark, the rule-based catch rate per kind, speed, a few example misses, a
        fingerprint of the set, and one record per sentence in ``items``.
    """
    clean = [o for o in outcomes if o.item.kind is Kind.CLEAN]
    damaged = [o for o in outcomes if o.item.kind is not Kind.CLEAN]
    per_kind = {k.value: _tally([o for o in outcomes if o.item.kind is k]) for k in Kind}
    damaged_tally, clean_tally = _tally(damaged), _tally(clean)
    rule_catch: dict[str, float | None] = {}
    for kind in DAMAGED_KINDS:
        group = [o for o in damaged if o.item.kind is kind]
        caught = sum(
            1
            for o in group
            if rule_based_supported(o.item.claim, o.item.evidence, epsilon) is False
        )
        rule_catch[kind.value] = _share(caught, len(group))
    catch, false_alarm = damaged_tally["flag_rate"], clean_tally["flag_rate"]
    marks = judge_cfg.targets
    return {
        "per_kind": per_kind,
        "catch_rate": catch,
        "false_alarm_rate": false_alarm,
        "catch_passes": catch is not None and catch >= marks.catch_rate_min,
        "false_alarm_passes": false_alarm is not None and false_alarm <= marks.false_alarm_max,
        "rule_based_catch_rate": rule_catch,
        "speed": _speed(outcomes),
        "missed": [_example(o) for o in damaged if o.judgement and not _flagged(o)][:EXAMPLES_MAX],
        "false_alarms": [_example(o) for o in clean if _flagged(o)][:EXAMPLES_MAX],
        "fingerprint": fingerprint([o.item for o in outcomes]),
        "items": [item_record(o, judge_cfg, epsilon) for o in outcomes],
    }

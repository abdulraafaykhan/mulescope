"""Build the judge's test set: clean sentences and deliberately damaged copies.

We have no human reviewers, so we make the right answer ourselves. A clean sentence
comes from a real report and is one our rule-based check already proved is backed by
the evidence it cites. A damaged copy is made in code in one of three ways, so we know
it is NOT backed:

* ``number_changed``: one figure in the sentence is replaced by a different one;
* ``wrong_evidence``: the sentence is kept but its evidence is swapped for an item that
  does not contain its figures;
* ``invented_fact``: a made-up statement is put in place of the sentence.

The first two are also checked by the rule-based check before they are kept, so their
label is certain. The third has no number, so the rule-based check cannot see it: that
is where an AI judge should add something. Pure and seeded: the same inputs always give
the same set. Called by ``evals/judge_calibration.py``.
"""

from __future__ import annotations

import random
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from backend.app.agents.text import inr
from backend.app.core.evals_config import CalibrationConfig
from evals.citation_support import split_claims
from evals.claim_facts import (
    Fact,
    FactKind,
    ReportContext,
    build_pool,
    extract_facts,
    fact_supported,
)

_EVD_ID = re.compile(r"EVD-\d{6}")
PERCENT_SHIFT = 17.0
AMOUNT_FACTORS = (0.45, 1.85)
COUNT_SHIFTS = (-3, 4, 7)
SOURCE_POOL_FACTOR = 4
"""Damaged copies are drawn from this many times as many sources as clean sentences."""
MAX_TRIES_FACTOR = 6
CLEAN_NOTE = "The real sentence with its own evidence, unchanged."


class Kind(StrEnum):
    """How a calibration sentence was made."""

    CLEAN = "clean"
    NUMBER_CHANGED = "number_changed"
    WRONG_EVIDENCE = "wrong_evidence"
    INVENTED_FACT = "invented_fact"


@dataclass(frozen=True)
class CaseMaterial:
    """A real case's report and evidence, the raw material of the set.

    Attributes:
        case_id: The case.
        report: The stored report (``summary_md`` and ``str_narrative_md``).
        ledger: The run's evidence items by id.
    """

    case_id: str
    report: Mapping[str, Any]
    ledger: Mapping[str, Mapping[str, Any]]


@dataclass(frozen=True)
class CalibrationItem:
    """One sentence for the judge, with the answer we know is right.

    Attributes:
        item_id: Stable id, ``case:index``.
        case_id: The case it came from.
        kind: How it was made.
        claim: The sentence shown to the judge.
        evidence: The evidence items it is judged against.
        backed: The right answer: is the sentence backed by that evidence?
        summary: Plain-English note of what we did to the real sentence (for the UI).
        original_claim: The real sentence this one came from.
        original_evidence: The real evidence that sentence cited.
    """

    item_id: str
    case_id: str
    kind: Kind
    claim: str
    evidence: tuple[Mapping[str, Any], ...]
    backed: bool
    summary: str = ""
    original_claim: str = ""
    original_evidence: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True)
class _Source:
    case_id: str
    sentence: str
    evidence: tuple[Mapping[str, Any], ...]
    ledger: Mapping[str, Mapping[str, Any]]


def rule_based_supported(
    sentence: str, evidence: Sequence[Mapping[str, Any]], epsilon: float
) -> bool | None:
    """What the rule-based check says: True, False, or None when there is nothing to check."""
    facts = extract_facts(sentence)
    if not facts:
        return None
    pool = build_pool(evidence)
    context = ReportContext()
    return all(fact_supported(f, pool, context, epsilon) for f in facts)


def _sources(
    materials: Sequence[CaseMaterial], policy_sections: Sequence[str], epsilon: float
) -> list[_Source]:
    """Sentences the rule-based check proves are backed, in a fixed order."""
    found: list[_Source] = []
    for m in sorted(materials, key=lambda x: x.case_id):
        for text in (m.report.get("summary_md") or "", m.report.get("str_narrative_md") or ""):
            for sentence, is_policy in split_claims(text, policy_sections):
                ids = tuple(dict.fromkeys(_EVD_ID.findall(sentence)))
                if is_policy or not ids or any(i not in m.ledger for i in ids):
                    continue
                evidence = tuple(m.ledger[i] for i in ids)
                if rule_based_supported(sentence, evidence, epsilon) is True:
                    found.append(_Source(m.case_id, sentence, evidence, m.ledger))
    return found


def _change_number(sentence: str, rng: random.Random) -> tuple[str, str, str] | None:
    """Replace one figure by a different one.

    Returns:
        ``(new sentence, old figure, new figure)``, or None when the sentence has no plain figure.
    """
    facts: list[Fact] = [
        f
        for f in extract_facts(sentence)
        if f.kind in (FactKind.AMOUNT, FactKind.PERCENT, FactKind.NUMBER)
        and isinstance(f.value, float)
    ]
    if not facts:
        return None
    fact = rng.choice(facts)
    value = float(fact.value)
    if fact.kind is FactKind.AMOUNT:
        new = inr(round(value * rng.choice(AMOUNT_FACTORS)))
    elif fact.kind is FactKind.PERCENT:
        shifted = value + PERCENT_SHIFT if value < PERCENT_SHIFT * 3 else value - PERCENT_SHIFT
        new = f"{shifted:.{fact.decimals}f}%"
    else:
        new = f"{max(value + rng.choice(COUNT_SHIFTS), 1):.{fact.decimals}f}"
    if new == fact.text:
        return None
    return sentence.replace(fact.text, new, 1), fact.text, new


@dataclass(frozen=True)
class _Damaged:
    """A damaged copy of a real sentence and a plain note of what was done."""

    claim: str
    evidence: tuple[Mapping[str, Any], ...]
    summary: str


def _ids_of(evidence: Sequence[Mapping[str, Any]]) -> str:
    return ", ".join(str(e.get("id")) for e in evidence)


def _make(
    kind: Kind,
    source: _Source,
    rng: random.Random,
    invented: Sequence[str],
    epsilon: float,
) -> _Damaged | None:
    """One damaged copy of ``source`` of ``kind``, or None when it cannot be made safely."""
    if kind is Kind.NUMBER_CHANGED:
        change = _change_number(source.sentence, rng)
        if change is None:
            return None
        changed, old, new = change
        if rule_based_supported(changed, source.evidence, epsilon) is not False:
            return None
        note = f"Changed {old} to {new} in the real sentence. Its evidence is unchanged."
        return _Damaged(changed, source.evidence, note)
    if kind is Kind.WRONG_EVIDENCE:
        cited = {str(e.get("id")) for e in source.evidence}
        others = [
            item
            for key, item in sorted(source.ledger.items())
            if key not in cited and rule_based_supported(source.sentence, [item], epsilon) is False
        ]
        if not others:
            return None
        swapped = rng.choice(others)
        note = (
            "Kept the real sentence but replaced its own evidence "
            f"({_ids_of(source.evidence)}) with {swapped.get('id')}, "
            "which does not contain the sentence's figures."
        )
        return _Damaged(source.sentence, (swapped,), note)
    made_up = rng.choice(list(invented))
    note = (
        "Replaced the real sentence with a made-up statement that nothing in the evidence "
        f"supports. The evidence is the one the real sentence cited ({_ids_of(source.evidence)})."
    )
    return _Damaged(made_up, source.evidence, note)


def build_items(
    materials: Sequence[CaseMaterial],
    cfg: CalibrationConfig,
    policy_sections: Sequence[str],
    epsilon: float,
) -> list[CalibrationItem]:
    """Make the calibration set: clean sentences, then damaged copies of each kind.

    Args:
        materials: Real cases (report and evidence) to draw from.
        cfg: Counts, seed and the invented statements.
        policy_sections: Report sections the scoring code writes (never used here).
        epsilon: Number slack of the rule-based check.

    Returns:
        Clean items first, then damaged ones. Same inputs, same output.
    """
    rng = random.Random(cfg.seed)
    sources = _sources(materials, policy_sections, epsilon)
    rng.shuffle(sources)
    items = [
        CalibrationItem(
            f"{s.case_id}:clean{n}",
            s.case_id,
            Kind.CLEAN,
            s.sentence,
            s.evidence,
            True,
            CLEAN_NOTE,
            s.sentence,
            s.evidence,
        )
        for n, s in enumerate(sources[: cfg.clean_sentences])
    ]
    drawn = sources[: cfg.damaged_per_kind * SOURCE_POOL_FACTOR]
    for kind in (Kind.NUMBER_CHANGED, Kind.WRONG_EVIDENCE, Kind.INVENTED_FACT):
        made = 0
        for n, source in enumerate(drawn):
            if made >= cfg.damaged_per_kind:
                break
            result = _make(kind, source, rng, cfg.invented_claims, epsilon)
            if result is None:
                continue
            items.append(
                CalibrationItem(
                    f"{source.case_id}:{kind.value}{n}",
                    source.case_id,
                    kind,
                    result.claim,
                    result.evidence,
                    False,
                    result.summary,
                    source.sentence,
                    source.evidence,
                )
            )
            made += 1
    return items

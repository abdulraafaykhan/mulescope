"""Compare two judges on the real sentences of one finished eval run.

Pure functions over the JSON ``judge-run`` saves. A saved run keeps only the sentences worth
looking at, so a sentence missing from one judge's file means that judge backed it and agreed
with the rule-based check. Used by ``services/judge_report.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from backend.app.domain.judge_compare import ZONE_BACKED

Record = Mapping[str, Any]

ZONE_NOT_BACKED: Final = "not_backed"
ZONE_REVIEW: Final = "review"
SentenceKey = tuple[str, str]


def summarise_run(run: Record) -> dict[str, Any]:
    """The numbers of one judge on one run, without its per-sentence records."""
    zones = run["zones"]
    return {
        "provider": run["provider"],
        "label": run["label"],
        "model": run["model"],
        "prompt_version": run["prompt_version"],
        "run": run["run"],
        "run_mode": run["run_mode"],
        "generated_at": run["generated_at"],
        "sentences": run["sentences"],
        "answered": run["answered"],
        "unavailable": run["unavailable"],
        "zones": zones,
        "flagged": zones.get(ZONE_NOT_BACKED, 0) + zones.get(ZONE_REVIEW, 0),
        "agreements": run["agreements"],
        "both_checked": run["both_checked"],
        "agreement_rate": run["agreement_rate"],
        "speed": run["speed"],
        "fingerprint": run["fingerprint"],
    }


def _key(item: Record) -> SentenceKey:
    return (item["case"], item["sentence"])


def _flagged(item: Record | None) -> bool:
    return item is not None and item["zone"] != ZONE_BACKED


def _index(items: Sequence[Record]) -> dict[SentenceKey, Record]:
    return {_key(i): i for i in items}


def overlap(first: Sequence[Record], second: Sequence[Record], sentences: int) -> dict[str, int]:
    """How the two judges' flags overlap: both, only the first, only the second, neither."""
    a, b = _index(first), _index(second)
    flagged_a = {k for k, v in a.items() if _flagged(v)}
    flagged_b = {k for k, v in b.items() if _flagged(v)}
    both = len(flagged_a & flagged_b)
    return {
        "both_flag": both,
        "only_first": len(flagged_a - flagged_b),
        "only_second": len(flagged_b - flagged_a),
        "neither": sentences - len(flagged_a | flagged_b),
    }


def _verdict(item: Record | None) -> dict[str, Any]:
    if item is None:
        return {"zone": ZONE_BACKED, "p_supports": None, "agreement": None, "why": None, "recorded": False}
    return {
        "zone": item["zone"],
        "p_supports": item["p_supports"],
        "agreement": item["agreement"],
        "why": item["why"],
        "recorded": True,
    }


def _entry(a: Record | None, b: Record | None, names: tuple[str, str]) -> dict[str, Any]:
    base = a or b or {}
    return {
        "case": base["case"],
        "sentence": base["sentence"],
        "evidence": base["evidence"],
        "rule_based": base["rule_based"],
        "rule_reason": base["rule_reason"],
        "verdicts": {names[0]: _verdict(a), names[1]: _verdict(b)},
    }


def differences(first: Sequence[Record], second: Sequence[Record], names: tuple[str, str]) -> dict[str, list[dict[str, Any]]]:
    """Sentences the judges treated differently, and sentences both flagged.

    ``both_flagged`` holds the strongest signals: both judges doubted the sentence (even if one
    only wanted a review). ``differ`` holds sentences where one judge backed it and the other did
    not.
    """
    a, b = _index(first), _index(second)
    split: dict[str, list[dict[str, Any]]] = {"differ": [], "both_flagged": []}
    for key in sorted(a.keys() | b.keys()):
        left, right = a.get(key), b.get(key)
        zone_left = left["zone"] if left else ZONE_BACKED
        zone_right = right["zone"] if right else ZONE_BACKED
        if _flagged(left) and _flagged(right):
            split["both_flagged"].append(_entry(left, right, names))
        elif zone_left != zone_right:
            split["differ"].append(_entry(left, right, names))
    return split

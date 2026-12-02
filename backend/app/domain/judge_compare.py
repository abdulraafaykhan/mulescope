"""Compare two saved judge results on the same calibration sentences, in plain words.

Pure functions over the JSON records ``judge-calibrate`` saves. Nothing here calls a judge or
reads a file; ``services/judge_report.py`` loads the files and calls these.

The comparison never names an overall winner. Each measure (catch rate, false alarms, speed,
tokens) says who did better on that measure, or that they were about equal, with the numbers
behind it. A sentence is "right" when the judge flagged a damaged one or backed a clean one.
Used by ``services/judge_report.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

Record = Mapping[str, Any]

ZONE_BACKED: Final = "backed"
KIND_CLEAN: Final = "clean"
KIND_INVENTED: Final = "invented_fact"
NOT_AVAILABLE: Final = "n/a"
SCORE_KEYS: Final = ("p_supports", "p_contradicts", "p_says_nothing", "same_subject", "confidence")


def pct(value: float | None) -> str:
    """A share as a percentage for a sentence (``12.5%``, ``100%``), ``n/a`` when unknown."""
    return NOT_AVAILABLE if value is None else f"{value:.1%}".replace(".0%", "%")


def leader(
    first: float | None, second: float | None, *, tie: float, higher_is_better: bool
) -> int | None:
    """Which of two rates is better: 0 for the first, 1 for the second, ``None`` for a tie.

    Args:
        first: Rate of the first judge, ``None`` when unknown.
        second: Rate of the second judge, ``None`` when unknown.
        tie: Rates closer than this count as equal.
        higher_is_better: ``True`` for a catch rate, ``False`` for a false alarm rate.

    Returns:
        ``None`` when either rate is unknown or they are within ``tie``.
    """
    if first is None or second is None or abs(first - second) <= tie:
        return None
    first_higher = first > second
    return 0 if first_higher == higher_is_better else 1


def is_right(item: Record) -> bool | None:
    """Whether the judge's verdict on one calibration record was correct.

    Returns:
        ``None`` when the judge gave no answer (service unavailable).
    """
    zone = item.get("zone")
    if zone is None:
        return None
    backed = zone == ZONE_BACKED
    return backed if item["expected_backed"] else not backed


def _group(per_kind: Mapping[str, Record], damaged: bool) -> dict[str, Any]:
    kinds = [v for k, v in per_kind.items() if (k != KIND_CLEAN) == damaged]
    answered = sum(v["answered"] for v in kinds)
    flagged = sum(v["flagged"] for v in kinds)
    rejected = sum(v["not_backed"] for v in kinds)
    return {
        "answered": answered,
        "flagged": flagged,
        "rejected_outright": rejected,
        "flag_rate": flagged / answered if answered else None,
        "rejected_rate": rejected / answered if answered else None,
    }


def summarise(calibration: Record, marks: Mapping[str, float]) -> dict[str, Any]:
    """The numbers of one judge, without its per-sentence records.

    Args:
        calibration: One saved ``judge_calibration_<provider>.json``.
        marks: ``catch_rate_min`` and ``false_alarm_max`` from ``config/evals.yaml``.

    Returns:
        Identity (provider, label, model, run), damaged and clean tallies (flagged and
        rejected outright), the pass marks recomputed from the current config, the rule-based
        catch rate per kind, speed, and the per-kind tallies.
    """
    damaged = _group(calibration["per_kind"], damaged=True)
    clean = _group(calibration["per_kind"], damaged=False)
    catch, alarm, alarm_hard = damaged["flag_rate"], clean["flag_rate"], clean["rejected_rate"]
    return {
        "provider": calibration["provider"],
        "label": calibration["label"],
        "model": calibration["model"],
        "prompt_version": calibration["prompt_version"],
        "source_run": calibration["source_run"],
        "generated_at": calibration["generated_at"],
        "fingerprint": calibration["fingerprint"],
        "damaged": damaged,
        "clean": clean,
        "catch_passes": catch is not None and catch >= marks["catch_rate_min"],
        "false_alarm_passes": alarm is not None and alarm <= marks["false_alarm_max"],
        "false_alarm_rejected_passes": alarm_hard is not None and alarm_hard <= marks["false_alarm_max"],
        "per_kind": calibration["per_kind"],
        "rule_based_catch_rate": calibration["rule_based_catch_rate"],
        "speed": calibration["speed"],
    }


def _counts(pairs: Sequence[tuple[bool, bool]]) -> dict[str, int]:
    return {
        "both_right": sum(1 for a, b in pairs if a and b),
        "only_first": sum(1 for a, b in pairs if a and not b),
        "only_second": sum(1 for a, b in pairs if b and not a),
        "both_wrong": sum(1 for a, b in pairs if not a and not b),
    }


def _answered_pairs(first: Sequence[Record], second: Sequence[Record]) -> list[tuple[Record, Record]]:
    by_id = {i["item"]: i for i in second}
    return [(i, by_id[i["item"]]) for i in first if i["item"] in by_id]


def head_to_head(first: Sequence[Record], second: Sequence[Record]) -> dict[str, Any]:
    """Count, per kind and in total, who was right on each shared sentence.

    Sentences either judge did not answer are left out of the counts and reported as ``skipped``.
    """
    by_kind: dict[str, list[tuple[bool, bool]]] = {}
    skipped = 0
    for a, b in _answered_pairs(first, second):
        right_a, right_b = is_right(a), is_right(b)
        if right_a is None or right_b is None:
            skipped += 1
            continue
        by_kind.setdefault(a["kind"], []).append((right_a, right_b))
    everything = [p for pairs in by_kind.values() for p in pairs]
    return {"by_kind": {k: _counts(v) for k, v in by_kind.items()}, "total": _counts(everything), "skipped": skipped}


def scores_of(item: Record | None) -> dict[str, Any]:
    """The five numbers a judge gave for one sentence; all ``None`` when it gave none."""
    return {key: None if item is None else item.get(key) for key in SCORE_KEYS}


def _verdict(item: Record) -> dict[str, Any]:
    return {
        "zone": item["zone"],
        **scores_of(item),
        "right": is_right(item),
        "why": item["why"],
    }


def sentence_entry(first: Record, second: Record, names: tuple[str, str]) -> dict[str, Any]:
    """One calibration sentence with its evidence, what we did to it and both verdicts."""
    return {
        "item": first["item"],
        "case": first["case"],
        "kind": first["kind"],
        "expected_backed": first["expected_backed"],
        "claim": first["claim"],
        "evidence": first["evidence"],
        "what_we_did": first["what_we_did"],
        "original_claim": first["original_claim"],
        "original_evidence": first["original_evidence"],
        "rule_based": first["rule_based"],
        "verdicts": {names[0]: _verdict(first), names[1]: _verdict(second)},
    }


def differences(first: Sequence[Record], second: Sequence[Record], names: tuple[str, str]) -> dict[str, list[dict[str, Any]]]:
    """Sentences where exactly one judge was right, and sentences both got wrong."""
    split: dict[str, list[dict[str, Any]]] = {"differ": [], "both_wrong": []}
    for a, b in _answered_pairs(first, second):
        right_a, right_b = is_right(a), is_right(b)
        if right_a is None or right_b is None or (right_a and right_b):
            continue
        bucket = "differ" if right_a != right_b else "both_wrong"
        split[bucket].append(sentence_entry(a, b, names))
    return split


def examples(first: Sequence[Record], second: Sequence[Record], names: tuple[str, str]) -> list[dict[str, Any]]:
    """One sentence of each kind (damaged kinds first), preferring one both judges got right."""
    chosen: dict[str, tuple[Record, Record]] = {}
    for a, b in _answered_pairs(first, second):
        kind = a["kind"]
        both = is_right(a) is True and is_right(b) is True
        if kind not in chosen or (both and not _both_right(chosen[kind])):
            chosen[kind] = (a, b)
    ordered = sorted(chosen, key=lambda k: k == KIND_CLEAN)
    return [sentence_entry(*chosen[k], names) for k in ordered]


def _both_right(pair: tuple[Record, Record]) -> bool:
    return is_right(pair[0]) is True and is_right(pair[1]) is True

def all_entries(first: Sequence[Record], second: Sequence[Record], names: tuple[str, str]) -> list[dict[str, Any]]:
    """Every shared calibration sentence with both verdicts, in the order they were built."""
    return [sentence_entry(a, b, names) for a, b in _answered_pairs(first, second)]

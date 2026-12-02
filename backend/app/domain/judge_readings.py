"""Plain-English readings of two judges' numbers, one line per measure.

Each reading says who did better on that one measure (or that they were about equal) and shows
the numbers behind it. The text is generated from the numbers, never written by hand and never
by an AI, so it cannot drift from the table next to it. There is no overall winner.
Used by ``services/judge_report.py``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from backend.app.domain.judge_compare import KIND_INVENTED, NOT_AVAILABLE, leader, pct

Summary = Mapping[str, Any]
Reading = dict[str, Any]

ABOUT_EQUAL: Final = "They are about equal."
ABOUT_SAME_SPEED: Final = "They are about the same."


@dataclass(frozen=True)
class ReadingMarks:
    """Marks the wording depends on, all from ``config/evals.yaml``.

    Attributes:
        tie_rate: Rates closer than this are called about equal.
        speed_ratio_notable: Speeds or token counts closer than this ratio are about the same.
        catch_rate_min: Lowest catch rate the judge must reach.
        false_alarm_max: Highest false alarm rate it may have.
    """

    tie_rate: float
    speed_ratio_notable: float
    catch_rate_min: float
    false_alarm_max: float


def _reading(
    measure: str, title: str, text: str, names: Sequence[str], best: int | None, *, ranked: bool = True
) -> Reading:
    """One measure in words. ``ranked`` is false when nothing says which judge is better there."""
    return {
        "measure": measure,
        "title": title,
        "text": text,
        "leader": None if best is None else names[best],
        "tie": ranked and best is None,
    }


def _verdict_line(labels: Sequence[str], best: int | None, equal: str, better: str) -> str:
    return equal if best is None else f"{labels[best]} {better}"


def _ratio_reading(
    measure: str, title: str, values: Sequence[float], unit: str, names: Sequence[str], labels: Sequence[str],
    notable: float, better: str, same: str,
) -> Reading:
    """Compare two positive amounts (time, tokens); the smaller one is better."""
    low, high = min(values), max(values)
    shown = " against ".join(f"{labels[i]} {values[i]:,.0f} {unit}" for i in range(len(values)))
    if low <= 0 or high / low < notable:
        return _reading(measure, title, f"{shown}. {same}", names, None)
    best = 0 if values[0] < values[1] else 1
    return _reading(measure, title, f"{shown}. {labels[best]} {better} ({high / low:.1f} times).", names, best)


def speed_readings(first: Summary, second: Summary, marks: ReadingMarks) -> list[Reading]:
    """Speed and token cost: typical answer time, and tokens used per sentence."""
    names = (first["provider"], second["provider"])
    labels = (first["label"], second["label"])
    speeds = (first["speed"], second["speed"])
    return [
        _ratio_reading(
            "speed", "Speed", [s["latency_ms_p50"] for s in speeds], "ms per answer", names, labels,
            marks.speed_ratio_notable, "answered faster", ABOUT_SAME_SPEED,
        ),
        _ratio_reading(
            "tokens", "Tokens used", [s["tokens_in_per_call"] for s in speeds], "tokens per answer", names, labels,
            marks.speed_ratio_notable, "used fewer tokens, which stretches a free quota further", ABOUT_SAME_SPEED,
        ),
    ]


def _rate_line(label: str, flagged: int, answered: int, rate: float | None) -> str:
    return f"{label} flagged {flagged} of {answered} ({pct(rate)})"


def calibration_readings(first: Summary, second: Summary, marks: ReadingMarks) -> list[Reading]:
    """One reading each for catch rate, false alarms, invented facts, speed and tokens.

    Args:
        first: ``judge_compare.summarise`` of the first judge.
        second: The same for the second judge, marked on the same sentences.
        marks: Wording marks and the two trust marks.
    """
    names = (first["provider"], second["provider"])
    labels = (first["label"], second["label"])
    both = (first, second)
    catch = [s["damaged"]["flag_rate"] for s in both]
    best_catch = leader(catch[0], catch[1], tie=marks.tie_rate, higher_is_better=True)
    alarm = [s["clean"]["flag_rate"] for s in both]
    best_alarm = leader(alarm[0], alarm[1], tie=marks.tie_rate, higher_is_better=False)
    catch_text = "; ".join(
        _rate_line(labels[i], s["damaged"]["flagged"], s["damaged"]["answered"], catch[i]) for i, s in enumerate(both)
    )
    alarm_text = "; ".join(
        _rate_line(labels[i], s["clean"]["flagged"], s["clean"]["answered"], alarm[i]) for i, s in enumerate(both)
    )
    outright = " and ".join(
        f"{labels[i]} {s['clean']['rejected_outright']} of {s['clean']['answered']}" for i, s in enumerate(both)
    )
    invented = [_invented_rate(s) for s in both]
    best_invented = leader(invented[0], invented[1], tie=marks.tie_rate, higher_is_better=True)
    rule = first["rule_based_catch_rate"].get(KIND_INVENTED)
    return [
        _reading(
            "catch", "Catching damaged sentences",
            f"Of the sentences we damaged on purpose, {catch_text}. The mark is at least {pct(marks.catch_rate_min)}. "
            + _verdict_line(labels, best_catch, ABOUT_EQUAL, "caught more."),
            names, best_catch,
        ),
        _reading(
            "false_alarm", "Leaving clean sentences alone",
            f"Of the clean sentences, {alarm_text}. The mark is at most {pct(marks.false_alarm_max)}. "
            f"Sent back as not backed, not just to review: {outright}. "
            + _verdict_line(labels, best_alarm, ABOUT_EQUAL, "raised fewer false alarms."),
            names, best_alarm,
        ),
        _reading(
            "invented", "Facts nobody wrote evidence for",
            f"These add a claim with no evidence behind it, so the rule-based check cannot see them "
            f"(it caught {pct(rule)}). {labels[0]} flagged {pct(invented[0])} and {labels[1]} flagged {pct(invented[1])}. "
            + _verdict_line(labels, best_invented, ABOUT_EQUAL, "caught more."),
            names, best_invented,
        ),
        *speed_readings(first, second, marks),
    ]


def _invented_rate(summary: Summary) -> float | None:
    tally = summary["per_kind"].get(KIND_INVENTED)
    return tally["flag_rate"] if tally else None


def run_readings(first: Summary, second: Summary, overlap: Summary, marks: ReadingMarks) -> list[Reading]:
    """Readings for a real run: flags, agreement with the rule-based check, speed, tokens.

    Flags and agreement have no leader: nothing here says which flags are real mistakes, and
    agreeing with the rule-based check is not the same as being right.

    Args:
        first: ``judge_run_compare.summarise_run`` of the first judge.
        second: The same for the second judge.
        overlap: ``judge_run_compare.overlap`` of the two (both, only first, only second).
        marks: Wording marks.
    """
    names = (first["provider"], second["provider"])
    labels = (first["label"], second["label"])
    flagged = " and ".join(f"{labels[i]} {s['flagged']}" for i, s in enumerate((first, second)))
    shared = overlap
    agree = " against ".join(f"{labels[i]} {pct(s['agreement_rate'])}" for i, s in enumerate((first, second)))
    checked = first["both_checked"] if first["both_checked"] else NOT_AVAILABLE
    return [
        _reading(
            "flags", "Sentences flagged",
            f"Of {first['sentences']} sentences, {flagged} were flagged. Both flagged {shared['both_flag']}, "
            f"only {labels[0]} {shared['only_first']}, only {labels[1]} {shared['only_second']}. More flags is not "
            "better or worse by itself: nothing here says which flags are real mistakes, so read the list below.",
            names, None, ranked=False,
        ),
        _reading(
            "agreement", "Agreeing with the rule-based check",
            f"Where the rule-based check could also decide ({checked} sentences), they agreed with it: {agree}. "
            "Agreeing is not the same as being right. The rule check cannot judge a sentence with no number, "
            "and it flags a figure the writer worked out itself.",
            names, None, ranked=False,
        ),
        *speed_readings(first, second, marks),
    ]

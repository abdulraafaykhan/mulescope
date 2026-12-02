"""Plain-English "why" lines for the judge's verdicts. Pure, no network.

Jev returns probabilities, not reasons, so a "why" cannot be quoted from the judge. This
builds it from two things we do know: the judge's own numbers, and what we did to the
sentence (``CalibrationItem.summary``). The lines only restate and compare; they never claim
to know the judge's reasoning. Called by ``evals/judge_scoring.py`` for the saved result.
"""

from __future__ import annotations

from backend.app.core.evals_config import JudgeConfig
from evals.judge_damage import CalibrationItem, Kind
from evals.judge_port import SupportJudgement, Zone

__all__ = ["explain"]


def _pct(value: float) -> str:
    return f"{value:.0%}"


def _numbers(j: SupportJudgement) -> str:
    return (
        f"It put {_pct(j.p_supports)} on the evidence supporting the sentence, "
        f"{_pct(j.p_contradicts)} on contradicting it and "
        f"{_pct(j.p_says_nothing)} on saying nothing."
    )


def _decision(j: SupportJudgement, cfg: JudgeConfig) -> str:
    low, high = _pct(1 - cfg.not_backed_at), _pct(cfg.backed_at)
    if j.zone is Zone.BACKED:
        return f"Support is at or above {high}, so it passed the sentence as backed."
    if j.zone is Zone.NOT_BACKED:
        return f"Support is at or below {low}, so it rejected the sentence."
    return f"Support is between {low} and {high}, so it could not decide and sent it to review."


def _doubts(j: SupportJudgement, cfg: JudgeConfig) -> list[str]:
    notes: list[str] = []
    if j.confidence < cfg.low_confidence:
        notes.append(f"It was only {_pct(j.confidence)} confident in that answer.")
    if j.same_subject < cfg.other_subject_below:
        notes.append(
            f"It also doubted that the evidence is about the same thing ({_pct(j.same_subject)})."
        )
    return notes


def _against_the_truth(item: CalibrationItem, zone: Zone) -> str:
    """Compare the verdict with the answer we know."""
    if item.kind is Kind.CLEAN:
        if zone is Zone.BACKED:
            return "That is correct: this is the real sentence and it matches its evidence."
        how = "rejected" if zone is Zone.NOT_BACKED else "sent to review"
        return (
            f"That is a false alarm: this is the real sentence with its own evidence, "
            f"but the judge {how} it. A review counts as flagged."
        )
    if zone is Zone.BACKED:
        return "That is a miss: we damaged this sentence, so it is not backed."
    if zone is Zone.NOT_BACKED:
        return "That is a correct catch: we damaged this sentence, so it is not backed."
    return "That counts as caught, but only as a review: we damaged this sentence."


def explain(item: CalibrationItem, judgement: SupportJudgement | None, cfg: JudgeConfig) -> str:
    """One short paragraph saying what the judge answered and whether that was right.

    Args:
        item: The sentence, with the note of what we did to it.
        judgement: The judge's answer, or ``None`` when it did not answer.
        cfg: Thresholds and the two "why" cut-offs.

    Returns:
        Plain text of three or four sentences.
    """
    if judgement is None:
        return "The judge did not answer, so this sentence is counted as unavailable."
    parts = [_numbers(judgement), _decision(judgement, cfg), *_doubts(judgement, cfg)]
    parts.append(_against_the_truth(item, judgement.zone))
    return " ".join(parts)

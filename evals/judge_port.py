"""The judge interface: one narrow question, "does this evidence back this sentence?".

The eval layer depends on ``SupportJudge`` only, never on a vendor. The real
implementation is ``evals/judge_jev.py``; tests use a fake. Because the judge only
measures, nothing here can change a case's disposition.

The answer is three probabilities (the evidence supports the claim, contradicts it,
or says nothing about it) and is cut into three zones: backed, not backed, and
review. "Review" is the honest middle: the judge is not sure, so a person should look.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from backend.app.core.errors import DomainError

__all__ = ["JudgeUnavailable", "SupportJudge", "SupportJudgement", "Zone", "zone_of"]


class JudgeUnavailable(DomainError):  # noqa: N818 - same naming as LLMUnavailable
    """The judge could not answer (no key, rate limit, timeout, bad reply).

    Callers record the sentence as "judge unavailable" and carry on; a run never
    fails because the judge is down.
    """


class Zone(StrEnum):
    """What the judge concluded about one sentence."""

    BACKED = "backed"
    NOT_BACKED = "not_backed"
    REVIEW = "review"


@dataclass(frozen=True)
class SupportJudgement:
    """The judge's answer for one sentence.

    Attributes:
        p_supports: Probability the evidence supports the claim.
        p_contradicts: Probability the evidence conflicts with the claim.
        p_says_nothing: Probability the evidence does not address the claim.
        same_subject: Probability the evidence is about what the claim is about.
        confidence: The service's own confidence in its top answer.
        zone: The verdict after applying the thresholds.
        latency_ms: Time the successful request took, for the speed numbers.
        tokens_in: Input tokens the service reports it used, for the cost numbers.
    """

    p_supports: float
    p_contradicts: float
    p_says_nothing: float
    same_subject: float
    confidence: float
    zone: Zone
    latency_ms: int = 0
    tokens_in: int = 0


def zone_of(p_supports: float, backed_at: float, not_backed_at: float) -> Zone:
    """Cut a probability of support into a zone.

    Args:
        p_supports: Probability the evidence supports the claim.
        backed_at: At or above this the sentence is backed.
        not_backed_at: At or below ``1 - not_backed_at`` the sentence is not backed.

    Returns:
        ``BACKED``, ``NOT_BACKED``, or ``REVIEW`` between the two cut-offs.
    """
    if p_supports >= backed_at:
        return Zone.BACKED
    if p_supports <= 1 - not_backed_at:
        return Zone.NOT_BACKED
    return Zone.REVIEW


class SupportJudge(Protocol):
    """Judges whether evidence backs a sentence. Implementations are interchangeable."""

    async def judge(self, claim: str, evidence: Sequence[Mapping[str, Any]]) -> SupportJudgement:
        """Return the judgement for ``claim`` given the evidence items it cites.

        Args:
            claim: One report sentence, with or without its citations.
            evidence: The evidence documents the sentence cites.

        Raises:
            JudgeUnavailable: When the judge cannot answer.
        """
        ...

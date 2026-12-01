"""Build the request the judge sees for one sentence. Pure, no network.

The state is the evidence and the claim; the questions are narrow and each asks one
thing. Two questions are asked in one request:

* ``relation`` (a choice): does the evidence support the claim, contradict it, or say
  nothing about it?
* ``same_subject`` (a yes/no): is the evidence about what the claim is about? A
  "contradiction" about a different subject is not a real contradiction, so this lets
  code tell the two apart.

Called by ``evals/judge_jev.py``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from evals.claim_facts import CITATION

RELATION = "relation"
SAME_SUBJECT = "same_subject"
SUPPORTS = "supports"
CONTRADICTS = "contradicts"
SAYS_NOTHING = "says_nothing"

RELATION_QUESTION: dict[str, Any] = {
    "type": "choice",
    "instructions": "How does the evidence relate to the claim?",
    "criteria": {
        SUPPORTS: (
            "The evidence states the claim, or clearly implies it, including by simple "
            "arithmetic on figures it gives."
        ),
        CONTRADICTS: (
            "The evidence states something that conflicts with the claim, "
            "such as a different figure."
        ),
        SAYS_NOTHING: "The evidence does not address the claim.",
    },
}
SAME_SUBJECT_QUESTION: dict[str, Any] = {
    "type": "noul",
    "instructions": "The evidence is about the same thing the claim is about.",
}


def strip_citations(sentence: str) -> str:
    """Remove ``[EVD-000123]`` tags: the judge sees the evidence itself, not its ids."""
    return " ".join(CITATION.sub(" ", sentence).split())


def evidence_text(item: Mapping[str, Any], data_chars: int) -> str:
    """One evidence item as plain text: its statement, then its stored data (capped)."""
    statement = str(item.get("statement") or "").strip()
    data = item.get("data")
    if not data:
        return statement
    compact = json.dumps(data, default=str, separators=(",", ":"))[:data_chars]
    return f"{statement} (data: {compact})"


def build_state(
    claim: str, evidence: Sequence[Mapping[str, Any]], evidence_chars: int, data_chars: int
) -> dict[str, Any]:
    """The state sent with the questions.

    Args:
        claim: The sentence to judge (citations are removed).
        evidence: The evidence items it cites.
        evidence_chars: Cap of all evidence text, so one request stays small.
        data_chars: Cap of the data shown for one evidence item.
    """
    texts: list[str] = []
    used = 0
    for item in evidence:
        text = evidence_text(item, data_chars)
        texts.append(text[: max(evidence_chars - used, 0)])
        used += len(text)
    return {"evidence": texts, "claim": strip_citations(claim)}


def build_request(
    claim: str,
    evidence: Sequence[Mapping[str, Any]],
    model: str,
    evidence_chars: int,
    data_chars: int,
) -> dict[str, Any]:
    """The full request body for ``POST .../v1/systemone``."""
    return {
        "state": build_state(claim, evidence, evidence_chars, data_chars),
        "model": model,
        "questions": {RELATION: RELATION_QUESTION, SAME_SUBJECT: SAME_SUBJECT_QUESTION},
    }

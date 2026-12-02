"""The two questions every AI judge is asked about every sentence.

They live in the domain so one definition serves both the request the eval layer sends
(``evals/judge_questions.py``) and the Judge page that shows people what was asked
(``services/judge_report.py``). Changing the wording changes what the judges answer, so a
change here needs a new ``judge.prompt_version`` in ``config/evals.yaml``.

* ``relation`` (a choice): does the evidence support the claim, contradict it, or say
  nothing about it?
* ``same_subject`` (a yes/no): is the evidence about what the claim is about? A
  "contradiction" about a different subject is not a real contradiction, so this lets
  code tell the two apart.
"""

from __future__ import annotations

from typing import Any, Final

RELATION: Final = "relation"
SAME_SUBJECT: Final = "same_subject"
SUPPORTS: Final = "supports"
CONTRADICTS: Final = "contradicts"
SAYS_NOTHING: Final = "says_nothing"

RELATION_QUESTION: Final[dict[str, Any]] = {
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
SAME_SUBJECT_QUESTION: Final[dict[str, Any]] = {
    "type": "noul",
    "instructions": "The evidence is about the same thing the claim is about.",
}
QUESTIONS: Final[dict[str, dict[str, Any]]] = {
    RELATION: RELATION_QUESTION,
    SAME_SUBJECT: SAME_SUBJECT_QUESTION,
}


def describe_questions() -> list[dict[str, Any]]:
    """The questions as plain data for the Judge page.

    Returns:
        One entry per question with its ``key``, answer ``type``, ``instructions`` and, for
        a choice, its ``options`` (each a ``key`` and what it means).
    """
    return [
        {
            "key": key,
            "type": question["type"],
            "instructions": question["instructions"],
            "options": [{"key": k, "meaning": v} for k, v in question.get("criteria", {}).items()],
        }
        for key, question in QUESTIONS.items()
    ]

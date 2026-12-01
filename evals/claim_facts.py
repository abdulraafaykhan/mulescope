"""Pull checkable facts out of a report sentence and look for them in evidence.

A "fact" is something a reader could verify: an amount, a percentage, a count,
a date, an account id. The sentence "38 senders paid ₹6,21,132" holds two
facts, 38 and 621132. A fact is supported when the evidence the sentence cites
contains it. Pure functions, no I/O. Called by ``evals/citation_support.py``.

How a shown number is matched with a stored one: reports show rounded numbers
(``₹6,21,132`` for 621131.7, ``36 minutes`` for 36.5, ``97%`` for 0.9737). A
shown number matches a stored value when the stored value rounds to it at the
precision shown, so no tolerance has to be guessed.

Known limit: this proves a number is present in the cited evidence, not that
the sentence reasons about it correctly, and a small number can match by
coincidence.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any

CITATION = re.compile(r"\[?EVD-\d{6}\]?")
# A date may be written "18 Oct 2026", "18 October 2026" or run together as "18Oct2026".
_DATE = re.compile(r"\b(\d{1,2})\s*([A-Za-z]{3,9})\.?,?\s*(\d{4})\b")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_MASKED = re.compile(r"\bX{4}\d{4}\b")
# "account ending 0045" names the masked account by its last four digits.
_ENDING = re.compile(r"\b(?:ending|ends with)\s+(\d{4})\b", re.IGNORECASE)
_ID = re.compile(r"\b[A-Z]{2,5}-\d+\b")
# Ends on a digit, so a comma or full stop after the amount is not part of it.
_MONEY = re.compile(r"₹\s?(\d(?:[\d,]*\d)?(?:\.\d+)?)")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s?%")
# "2,669" and "1,23,456" are one number; "10, 20" is two.
_NUMBER = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?")
MONTH_PREFIX_LENGTH = 3
PERCENT_SCALE = 100.0
"""A percentage shown as 97% may be stored as the fraction 0.97."""
HALF = 0.5


class FactKind(StrEnum):
    """Kinds of checkable fact."""

    AMOUNT = "amount"
    PERCENT = "percent"
    NUMBER = "number"
    DATE = "date"
    MASKED_ACCOUNT = "masked_account"
    ID = "id"


@dataclass(frozen=True)
class Fact:
    """One checkable fact found in a sentence.

    Attributes:
        kind: What sort of fact it is.
        value: The number, or the ISO date / account text for the other kinds.
        decimals: Decimal places shown, which sets how closely a stored value must round to it.
        text: How it appeared in the sentence, for messages.
    """

    kind: FactKind
    value: float | str
    decimals: int
    text: str


@dataclass(frozen=True)
class ReportContext:
    """What the report may state that is not in any evidence item: the case itself.

    Attributes:
        dates: ISO dates of the case window (start and end).
        masked_account: The masked account number shown in the report, if known.
        numbers: Figures of the case itself, such as the risk score and its scale.
            The scoring code produces them, so they are in no evidence item.
    """

    dates: frozenset[str] = frozenset()
    masked_account: str | None = None
    numbers: frozenset[float] = frozenset()


@dataclass
class EvidencePool:
    """Everything the cited evidence says, ready to search.

    Attributes:
        shown: Numbers written in the evidence statements, exactly as displayed.
        stored: Numeric values saved in the evidence data (unrounded).
        text: Statements and data as lowercase text, for ids and account numbers.
    """

    shown: set[float] = field(default_factory=set)
    stored: list[float] = field(default_factory=list)
    text: str = ""


def _decimals(token: str) -> int:
    return len(token.split(".", 1)[1]) if "." in token else 0


def _parse_date(day: str, month: str, year: str) -> str | None:
    try:
        parsed = datetime.strptime(f"{day} {month[:MONTH_PREFIX_LENGTH]} {year}", "%d %b %Y")
    except ValueError:
        return None
    return parsed.date().isoformat()


def _number_fact(kind: FactKind, token: str, text: str) -> Fact:
    return Fact(kind, float(token.replace(",", "")), _decimals(token), text)


def extract_facts(sentence: str) -> list[Fact]:
    """Return the checkable facts in ``sentence``, ignoring its ``EVD-`` citations.

    Facts are taken out in a fixed order (dates, account numbers, ids, amounts,
    percentages, then bare numbers) and removed from the text as they are found,
    so "₹6,21,132" is one amount and not also the number 6.
    """
    rest = CITATION.sub(" ", sentence)
    facts: list[Fact] = []

    def take(pattern: re.Pattern[str], build: Any) -> None:
        nonlocal rest

        def replace(match: re.Match[str]) -> str:
            fact = build(match)
            if fact is None:
                return match.group(0)
            facts.append(fact)
            return " "

        rest = pattern.sub(replace, rest)

    def date_fact(m: re.Match[str]) -> Fact | None:
        iso = _parse_date(m.group(1), m.group(2), m.group(3))
        return Fact(FactKind.DATE, iso, 0, m.group(0)) if iso else None

    take(_ENDING, lambda m: Fact(FactKind.MASKED_ACCOUNT, f"XXXX{m.group(1)}", 0, m.group(0)))
    take(_DATE, date_fact)
    take(_ISO_DATE, lambda m: Fact(FactKind.DATE, m.group(0), 0, m.group(0)))
    take(_MASKED, lambda m: Fact(FactKind.MASKED_ACCOUNT, m.group(0), 0, m.group(0)))
    take(_ID, lambda m: Fact(FactKind.ID, m.group(0), 0, m.group(0)))
    take(_MONEY, lambda m: _number_fact(FactKind.AMOUNT, m.group(1), m.group(0)))
    take(_PERCENT, lambda m: _number_fact(FactKind.PERCENT, m.group(1), m.group(0)))
    take(_NUMBER, lambda m: _number_fact(FactKind.NUMBER, m.group(0), m.group(0)))
    return facts


def _numeric_leaves(value: Any) -> Iterable[float]:
    """Yield every number stored anywhere inside an evidence ``data`` value."""
    if isinstance(value, bool):
        return
    if isinstance(value, int | float):
        yield float(value)
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _numeric_leaves(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _numeric_leaves(item)


def build_pool(evidence: Iterable[Mapping[str, Any]]) -> EvidencePool:
    """Collect what the cited evidence items say (statements and stored data)."""
    pool = EvidencePool()
    parts: list[str] = []
    for item in evidence:
        statement = str(item.get("statement") or "")
        data = item.get("data") or {}
        pool.shown.update(
            float(f.value) for f in extract_facts(statement) if isinstance(f.value, float)
        )
        pool.stored.extend(_numeric_leaves(data))
        parts.append(statement)
        parts.append(json.dumps(data, default=str))
    pool.text = "\n".join(parts).lower()
    return pool


def fact_supported(fact: Fact, pool: EvidencePool, context: ReportContext, epsilon: float) -> bool:
    """Say whether the cited evidence (or the case itself) contains ``fact``."""
    if fact.kind is FactKind.DATE:
        return fact.value in context.dates
    if fact.kind is FactKind.MASKED_ACCOUNT:
        return fact.value == context.masked_account or str(fact.value).lower() in pool.text
    if fact.kind is FactKind.ID:
        return str(fact.value).lower() in pool.text
    shown = float(fact.value)
    # The case's own figures (risk score and scale) excuse plain numbers only, never a
    # percentage or an amount, so a made-up "100%" still has to be in the evidence.
    own = context.numbers if fact.kind is FactKind.NUMBER else frozenset()
    if any(abs(shown - s) <= epsilon for s in pool.shown | own):
        return True
    scales = (1.0, PERCENT_SCALE) if fact.kind is FactKind.PERCENT else (1.0,)
    slack = HALF * 10 ** (-fact.decimals) + epsilon
    return any(abs(x * scale - shown) <= slack for x in pool.stored for scale in scales)

"""Unit tests for the AI judge pieces that need no network: zones, questions, the HTTP
adapter (against a fake transport), the calibration set and the judge's score."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import httpx
import pytest

from backend.app.core.evals_config import JudgeConfig, load_evals_config
from backend.app.core.settings import CONFIG_DIR
from evals.judge_damage import (
    CalibrationItem,
    CaseMaterial,
    Kind,
    build_items,
    rule_based_supported,
)
from evals.judge_jev import JevSupportJudge
from evals.judge_port import JudgeUnavailable, SupportJudgement, Zone, zone_of
from evals.judge_questions import build_request, build_state, strip_citations
from evals.judge_scoring import fingerprint, judge_items, score_judge
from evals.judge_why import explain

pytestmark = pytest.mark.unit

CFG = load_evals_config(CONFIG_DIR)
FAST = CFG.judge.model_copy(update={"backoff_seconds": 0, "requests_per_minute": 6000})


def _reply(p_supports: float = 0.99) -> dict[str, Any]:
    rest = (1 - p_supports) / 2
    return {
        "answers": {
            "relation": {
                "choice": "supports",
                "probabilities": {
                    "supports": p_supports,
                    "contradicts": rest,
                    "says_nothing": rest,
                },
                "confidence": 0.9,
            },
            "same_subject": {"noul": 0.95},
        }
    }


# --- zones -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("p", "zone"),
    [
        (0.99, Zone.BACKED),
        (0.85, Zone.BACKED),
        (0.5, Zone.REVIEW),
        (0.15, Zone.NOT_BACKED),
        (0.01, Zone.NOT_BACKED),
    ],
)
def test_zone_of(p: float, zone: Zone) -> None:
    assert zone_of(p, backed_at=0.85, not_backed_at=0.85) is zone


# --- questions ----------------------------------------------------------------


def test_strip_citations_removes_evidence_tags() -> None:
    assert strip_citations("38 senders paid in. [EVD-000001][EVD-000002]") == "38 senders paid in."


def test_state_caps_evidence_and_never_carries_ids() -> None:
    item = {"id": "EVD-000001", "statement": "x" * 500, "data": {"v": 1}}
    state = build_state("claim [EVD-000001]", [item, item], evidence_chars=300, data_chars=20)
    assert state["claim"] == "claim"
    assert sum(len(t) for t in state["evidence"]) <= 300
    assert "EVD-" not in str(state)


def test_request_asks_both_questions() -> None:
    body = build_request("c", [{"statement": "s"}], "m", 100, 10)
    assert set(body["questions"]) == {"relation", "same_subject"}
    assert body["model"] == "m"


# --- the HTTP adapter ---------------------------------------------------------


async def _judge(handler: Any) -> JevSupportJudge:
    return JevSupportJudge(FAST, "test-key", transport=httpx.MockTransport(handler))


async def test_adapter_parses_a_good_reply_and_sends_the_key() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json=_reply(0.99))

    judge = await _judge(handler)
    result = await judge.judge("claim", [{"statement": "s"}])
    await judge.aclose()
    assert result.zone is Zone.BACKED
    assert seen["auth"] == "Bearer test-key"


async def test_adapter_retries_a_rate_limit() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429) if calls["n"] == 1 else httpx.Response(200, json=_reply(0.05))

    judge = await _judge(handler)
    result = await judge.judge("claim", [{"statement": "s"}])
    await judge.aclose()
    assert calls["n"] == 2
    assert result.zone is Zone.NOT_BACKED


@pytest.mark.parametrize(
    "response",
    [httpx.Response(401), httpx.Response(400), httpx.Response(200, json={"answers": {}})],
    ids=["bad-key", "bad-request", "odd-shape"],
)
async def test_adapter_turns_failures_into_judge_unavailable(response: httpx.Response) -> None:
    judge = await _judge(lambda request: response)
    with pytest.raises(JudgeUnavailable):
        await judge.judge("claim", [{"statement": "s"}])
    await judge.aclose()


async def test_adapter_gives_up_after_the_attempt_limit() -> None:
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503)

    judge = await _judge(handler)
    with pytest.raises(JudgeUnavailable):
        await judge.judge("claim", [{"statement": "s"}])
    await judge.aclose()
    assert calls["n"] == FAST.max_attempts


# --- the calibration set ------------------------------------------------------


def _material(case_id: str) -> CaseMaterial:
    ledger = {
        "EVD-000001": {
            "id": "EVD-000001",
            "statement": "38 senders paid ₹6,21,132 in 52 credits in the window.",
            "data": {},
        },
        "EVD-000002": {
            "id": "EVD-000002",
            "statement": "KYC records the customer as a shopkeeper.",
            "data": {},
        },
        "EVD-000003": {
            "id": "EVD-000003",
            "statement": "Money left a median of 36 minutes after it arrived.",
            "data": {},
        },
    }
    report = {
        "summary_md": "\n".join(
            [
                "## Findings",
                "38 senders paid ₹6,21,132 in 52 credits in the window. [EVD-000001]",
                "Money left a median of 36 minutes after it arrived, very quick. [EVD-000003]",
                "## Risk score",
                "The policy scored the case 72 out of 100 from signals shown. [EVD-000001]",
            ]
        )
    }
    return CaseMaterial(case_id, report, ledger)


def _items() -> list[CalibrationItem]:
    cfg = CFG.judge.calibration.model_copy(update={"clean_sentences": 4, "damaged_per_kind": 3})
    mats = [_material(f"CASE-{n:04d}") for n in range(1, 5)]
    return build_items(
        mats, cfg, CFG.claim_support.policy_sections, CFG.claim_support.number_epsilon
    )


def test_the_calibration_set_is_the_same_every_time() -> None:
    assert [i.item_id for i in _items()] == [i.item_id for i in _items()]


def test_every_kind_is_made_and_labelled_correctly() -> None:
    items = _items()
    kinds = {i.kind for i in items}
    assert kinds == set(Kind)
    assert all(i.backed for i in items if i.kind is Kind.CLEAN)
    assert not any(i.backed for i in items if i.kind is not Kind.CLEAN)


def test_clean_sentences_pass_and_damaged_numbers_fail_the_rule_based_check() -> None:
    eps = CFG.claim_support.number_epsilon
    for i in _items():
        verdict = rule_based_supported(i.claim, i.evidence, eps)
        if i.kind is Kind.CLEAN:
            assert verdict is True
        if i.kind in (Kind.NUMBER_CHANGED, Kind.WRONG_EVIDENCE):
            assert verdict is False


def test_invented_facts_are_invisible_to_the_rule_based_check() -> None:
    eps = CFG.claim_support.number_epsilon
    invented = [i for i in _items() if i.kind is Kind.INVENTED_FACT]
    assert invented
    assert all(rule_based_supported(i.claim, i.evidence, eps) is None for i in invented)


# --- scoring the judge --------------------------------------------------------


_Key = tuple[str, tuple[str, ...]]


def _key(claim: str, evidence: Sequence[Mapping[str, Any]]) -> _Key:
    """A damaged sentence can share its text with a clean one, so the evidence is in the key."""
    return claim, tuple(str(e.get("id")) for e in evidence)


class _FakeJudge:
    """Backs every sentence unless told otherwise; unavailable for chosen sentences."""

    def __init__(self, flag: set[_Key], down: set[_Key] | None = None) -> None:
        self._flag, self._down = flag, down or set()

    async def judge(self, claim: str, evidence: Sequence[Mapping[str, Any]]) -> SupportJudgement:
        key = _key(claim, evidence)
        if key in self._down:
            raise JudgeUnavailable("down")
        p = 0.02 if key in self._flag else 0.99
        return SupportJudgement(p, (1 - p) / 2, (1 - p) / 2, 0.9, 0.9, zone_of(p, 0.85, 0.85))


async def test_a_perfect_judge_passes_and_a_blind_one_fails() -> None:
    items = _items()
    damaged = {_key(i.claim, i.evidence) for i in items if i.kind is not Kind.CLEAN}
    clean = {_key(i.claim, i.evidence) for i in items if i.kind is Kind.CLEAN}
    assert not damaged & clean

    perfect = score_judge(await judge_items(_FakeJudge(damaged), items), CFG.judge, 1e-6)
    assert perfect["catch_rate"] == 1.0
    assert perfect["false_alarm_rate"] == 0.0
    assert perfect["catch_passes"] and perfect["false_alarm_passes"]

    blind = score_judge(await judge_items(_FakeJudge(set()), items), CFG.judge, 1e-6)
    assert blind["catch_rate"] == 0.0
    assert not blind["catch_passes"]
    assert blind["missed"]


async def test_an_unavailable_judge_is_counted_not_hidden() -> None:
    items = _items()
    down = {_key(items[0].claim, items[0].evidence)}
    scored = score_judge(await judge_items(_FakeJudge(set(), down), items), CFG.judge, 1e-6)
    total = sum(t["unavailable"] for t in scored["per_kind"].values())
    assert total >= 1


def test_judge_config_matches_the_yaml() -> None:
    assert isinstance(CFG.judge, JudgeConfig)
    assert CFG.judge.provider().model == "jev-latest"


# --- two services, one set -----------------------------------------------------


def test_both_services_are_configured() -> None:
    assert set(CFG.judge.providers) == {"typesafe", "codiv"}
    assert CFG.judge.provider("codiv").model == "openjev-latest"
    assert CFG.judge.provider("typesafe").base_url != CFG.judge.provider("codiv").base_url


async def test_the_adapter_asks_the_service_it_was_given() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["host"] = request.url.host
        seen["model"] = request.read().decode()
        return httpx.Response(200, json=_reply())

    judge = JevSupportJudge(FAST, "k", transport=httpx.MockTransport(handler), provider="codiv")
    await judge.judge("claim", [{"statement": "s"}])
    await judge.aclose()
    assert seen["host"] == "api.codiv.ai"
    assert '"model":"openjev-latest"' in seen["model"].replace(" ", "")


def test_the_fingerprint_names_the_set_and_changes_with_it() -> None:
    items = _items()
    assert fingerprint(items) == fingerprint(list(items))
    assert fingerprint(items) != fingerprint(items[:-1])


async def test_each_sentence_is_kept_as_a_record_without_evidence_ids() -> None:
    items = _items()
    scored = score_judge(await judge_items(_FakeJudge(set()), items), CFG.judge, 1e-6)
    assert len(scored["items"]) == len(items)
    first = scored["items"][0]
    assert first["evidence"] and "EVD-" not in first["claim"]
    assert {"kind", "expected_backed", "rule_based", "zone", "p_supports"} <= set(first)
    assert scored["fingerprint"] == fingerprint(items)


# --- what we did to each sentence, and the plain-English "why" ------------------


def _first(kind: Kind) -> CalibrationItem:
    return next(i for i in _items() if i.kind is kind)


def _answer(p: float, same: float = 0.9, confidence: float = 0.9) -> SupportJudgement:
    other = (1 - p) / 2
    return SupportJudgement(p, other, other, same, confidence, zone_of(p, 0.85, 0.85))


def test_every_item_says_what_was_done_and_keeps_the_real_sentence() -> None:
    for item in _items():
        assert item.summary
        assert item.original_claim
        assert item.original_evidence
    assert _first(Kind.CLEAN).claim == _first(Kind.CLEAN).original_claim
    assert "Changed" in _first(Kind.NUMBER_CHANGED).summary
    assert "replaced its own evidence" in _first(Kind.WRONG_EVIDENCE).summary
    assert "made-up" in _first(Kind.INVENTED_FACT).summary


def test_the_note_names_the_real_change() -> None:
    item = _first(Kind.NUMBER_CHANGED)
    assert item.claim != item.original_claim
    assert item.original_claim.count("[EVD") == item.claim.count("[EVD")


def test_why_for_a_correct_catch_says_it_was_caught() -> None:
    item = _first(Kind.NUMBER_CHANGED)
    text = explain(item, _answer(0.02), CFG.judge)
    assert "rejected" in text
    assert "correct catch" in text
    assert item.summary not in text  # the page shows "what we did" next to it, not twice


def test_why_for_a_miss_says_so() -> None:
    text = explain(_first(Kind.INVENTED_FACT), _answer(0.99), CFG.judge)
    assert "passed the sentence as backed" in text
    assert "That is a miss" in text


def test_why_for_a_clean_sentence_sent_to_review_is_a_false_alarm() -> None:
    text = explain(_first(Kind.CLEAN), _answer(0.5, confidence=0.4), CFG.judge)
    assert "sent it to review" in text
    assert "false alarm" in text
    assert "only 40% confident" in text


def test_why_mentions_a_doubtful_subject_and_an_unavailable_judge() -> None:
    text = explain(_first(Kind.WRONG_EVIDENCE), _answer(0.05, same=0.1), CFG.judge)
    assert "doubted that the evidence is about the same thing" in text
    assert "did not answer" in explain(_first(Kind.CLEAN), None, CFG.judge)


async def test_the_saved_record_carries_the_why_and_the_change() -> None:
    items = _items()
    scored = score_judge(await judge_items(_FakeJudge(set()), items), CFG.judge, 1e-6)
    first = scored["items"][0]
    assert first["why"] and first["what_we_did"] and first["original_claim"]
    assert first["original_evidence"]

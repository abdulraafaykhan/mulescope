"""Judge page service: reads saved judge files and compares two judges fairly."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from backend.app.core.errors import NotFound
from backend.app.domain.judge_questions import describe_questions
from backend.app.domain.judge_readings import ReadingMarks
from backend.app.services.judge_report import JudgeReportService
from evals.judge_questions import build_request

pytestmark = pytest.mark.unit

MARKS = ReadingMarks(tie_rate=0.02, speed_ratio_notable=1.5, catch_rate_min=0.9, false_alarm_max=0.05)
PROVIDERS = ["alpha", "beta"]
SPEED_FAST = {"calls": 3, "latency_ms_p50": 100, "latency_ms_p95": 150, "tokens_in_total": 300, "tokens_in_per_call": 100}
SPEED_SLOW = {**SPEED_FAST, "latency_ms_p50": 400, "tokens_in_per_call": 50}

# (item id, kind, zone given by the judge)
SENTENCES = [("c:1", "clean", None), ("c:2", "number_changed", None), ("c:3", "invented_fact", None)]


def _item(item_id: str, kind: str, zone: str) -> dict[str, Any]:
    return {
        "item": item_id, "case": "CASE-0001", "kind": kind, "expected_backed": kind == "clean",
        "claim": f"claim {item_id}", "evidence": ["e"], "what_we_did": "w", "original_claim": "o",
        "original_evidence": ["oe"], "rule_based": "supported", "zone": zone, "p_supports": 0.5, "p_contradicts": 0.3,
        "p_says_nothing": 0.2, "same_subject": 0.9, "confidence": 0.7, "why": f"why {zone}",
    }


def _tally(items: list[dict[str, Any]]) -> dict[str, Any]:
    flagged = [i for i in items if i["zone"] != "backed"]
    hard = [i for i in flagged if i["zone"] == "not_backed"]
    return {"items": len(items), "answered": len(items), "unavailable": 0, "flagged": len(flagged),
            "not_backed": len(hard), "review": len(flagged) - len(hard), "flag_rate": len(flagged) / len(items)}


def _calibration(provider: str, zones: list[str], speed: dict[str, Any], fingerprint: str = "fp") -> dict[str, Any]:
    items = [_item(i, k, z) for (i, k, _), z in zip(SENTENCES, zones, strict=True)]
    return {
        "provider": provider, "label": provider.title(), "model": "m", "prompt_version": "p", "source_run": "EVAL-1",
        "generated_at": "t", "fingerprint": fingerprint, "speed": speed,
        "per_kind": {k: _tally([i for i in items if i["kind"] == k]) for k in {i["kind"] for i in items}},
        "rule_based_catch_rate": {"invented_fact": 0.0}, "items": items,
    }


def _write(root: Path, name: str, data: dict[str, Any]) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def _service(root: Path) -> JudgeReportService:
    return JudgeReportService(root, PROVIDERS, MARKS)


async def test_two_judges_on_the_same_set_are_compared(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "not_backed", "review"], SPEED_FAST))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["review", "not_backed", "not_backed"], SPEED_SLOW))
    result = await _service(tmp_path).calibration()
    comparison = result["comparison"]
    assert result["note"] is None
    # alpha is right on clean and both damaged; beta flagged the clean one, so only alpha is right there.
    assert comparison["head_to_head"]["total"] == {"both_right": 2, "only_first": 1, "only_second": 0, "both_wrong": 0}
    assert [e["item"] for e in comparison["differ"]] == ["c:1"]
    assert {r["measure"]: r["leader"] for r in comparison["readings"]}["speed"] == "alpha"
    assert {r["measure"]: r["leader"] for r in comparison["readings"]}["tokens"] == "beta"


async def test_clean_sentence_sent_to_review_counts_as_flagged_not_rejected(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["review", "not_backed", "not_backed"], SPEED_FAST))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["backed", "not_backed", "not_backed"], SPEED_FAST))
    summary = (await _service(tmp_path).calibration())["providers"][0]
    assert summary["clean"]["flagged"] == 1
    assert summary["clean"]["rejected_outright"] == 0
    assert summary["false_alarm_passes"] is False
    assert summary["false_alarm_rejected_passes"] is True


async def test_different_sentence_sets_are_not_compared(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "review", "review"], SPEED_FAST, "one"))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["backed", "review", "review"], SPEED_FAST, "two"))
    result = await _service(tmp_path).calibration()
    assert result["comparison"] is None
    assert len(result["providers"]) == len(PROVIDERS)
    assert "not marked on the same sentences" in result["note"]


async def test_one_missing_judge_is_left_out(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "review", "review"], SPEED_FAST))
    result = await _service(tmp_path).calibration()
    assert [p["provider"] for p in result["providers"]] == ["alpha"]
    assert result["comparison"] is None and result["note"]


async def test_no_files_gives_an_empty_page_not_an_error(tmp_path: Path) -> None:
    assert (await _service(tmp_path).calibration())["providers"] == []
    assert (await _service(tmp_path).run("EVAL-0001"))["providers"] == []


def _judged_run(provider: str, flags: dict[str, str], fingerprint: str = "fp") -> dict[str, Any]:
    items = [
        {"case": "CASE-0001", "sentence": s, "evidence": ["e"], "rule_based": "supported", "rule_reason": "",
         "agreement": "judge_only_flags", "zone": z, "p_supports": 0.1, "why": f"{provider} says {z}"}
        for s, z in flags.items()
    ]
    return {
        "run": "EVAL-0001", "run_mode": "live", "provider": provider, "label": provider.title(), "model": "m",
        "prompt_version": "p", "generated_at": "t", "sentences": 10, "answered": 10, "unavailable": 0,
        "zones": {"backed": 10 - len(flags), "review": len(flags)}, "agreements": {}, "both_checked": 8,
        "agreement_rate": 0.75, "speed": SPEED_FAST, "fingerprint": fingerprint, "items": items,
    }


async def test_run_overlap_and_differences(tmp_path: Path) -> None:
    _write(tmp_path, "judged_runs/EVAL-0001_alpha.json", _judged_run("alpha", {"s1": "review", "s2": "not_backed", "s3": "review"}))
    _write(tmp_path, "judged_runs/EVAL-0001_beta.json", _judged_run("beta", {"s1": "not_backed", "s4": "review"}))
    comparison = (await _service(tmp_path).run("EVAL-0001"))["comparison"]
    assert comparison["overlap"] == {"both_flag": 1, "only_first": 2, "only_second": 1, "neither": 6}
    # s1 was flagged by both even though one only wanted a review; the others are splits.
    assert [e["sentence"] for e in comparison["both_flagged"]] == ["s1"]
    assert [e["sentence"] for e in comparison["differ"]] == ["s2", "s3", "s4"]
    # Flag counts cannot rank the judges, so they must not be called a tie either.
    flags = next(r for r in comparison["readings"] if r["measure"] == "flags")
    assert flags["leader"] is None and flags["tie"] is False
    split = comparison["differ"][0]["verdicts"]["beta"]
    assert split["zone"] == "backed" and split["recorded"] is False


@pytest.mark.parametrize("run_id", ["../secrets", "a/b", "EVAL 1", ""])
async def test_run_id_cannot_leave_the_folder(tmp_path: Path, run_id: str) -> None:
    with pytest.raises(NotFound):
        await _service(tmp_path).run(run_id)


async def test_every_verdict_carries_all_five_scores(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "review", "review"], SPEED_FAST))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["backed", "review", "review"], SPEED_FAST))
    entry = (await _service(tmp_path).sentences())["rows"][0]
    for verdict in entry["verdicts"].values():
        assert (verdict["p_supports"], verdict["p_contradicts"], verdict["p_says_nothing"]) == (0.5, 0.3, 0.2)
        assert (verdict["same_subject"], verdict["confidence"]) == (0.9, 0.7)


async def test_sentences_lists_every_shared_sentence(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "review", "review"], SPEED_FAST))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["backed", "review", "review"], SPEED_FAST))
    result = await _service(tmp_path).sentences()
    assert [r["item"] for r in result["rows"]] == [i for i, _, _ in SENTENCES]
    assert result["names"] == PROVIDERS


async def test_sentences_are_withheld_when_the_sets_differ(tmp_path: Path) -> None:
    _write(tmp_path, "judge_calibration_alpha.json", _calibration("alpha", ["backed", "review", "review"], SPEED_FAST, "one"))
    _write(tmp_path, "judge_calibration_beta.json", _calibration("beta", ["backed", "review", "review"], SPEED_FAST, "two"))
    result = await _service(tmp_path).sentences()
    assert result["rows"] == [] and result["note"]


def test_questions_shown_are_the_questions_sent() -> None:
    sent = build_request("claim", [], "model", 100, 100)["questions"]
    shown = {q["key"]: q for q in describe_questions()}
    assert set(shown) == set(sent)
    for key, question in sent.items():
        assert shown[key]["instructions"] == question["instructions"]
        assert {o["key"]: o["meaning"] for o in shown[key]["options"]} == question.get("criteria", {})

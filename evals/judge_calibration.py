"""Can the judge be trusted? Test it on sentences whose right answer we know.

``uv run judge-calibrate`` (or ``python -m evals.judge_calibration``) takes real reports
from a finished eval run (read-only), builds the clean and damaged set in
``evals/judge_damage.py``, asks the judge about every sentence, and scores it:

* catch rate: of the damaged sentences, how many it flagged (not backed or review);
* false alarm rate: of the clean sentences, how many it flagged;
* the same two numbers for the rule-based check, for comparison.

The judge is only used for measuring after it passes these marks (``judge.targets`` in
``config/evals.yaml``). Nothing here writes to the database.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pymongo import AsyncMongoClient

from backend.app.core.evals_config import JudgeConfig, load_evals_config
from backend.app.core.logging import configure_logging
from backend.app.core.settings import PROJECT_ROOT, EvalsSettings
from backend.app.repositories.mongo.investigation_repos import (
    MongoEvalRepository,
    MongoEvidenceRepository,
    MongoReportRepository,
)
from evals.judge_damage import (
    CalibrationItem,
    CaseMaterial,
    Kind,
    build_items,
    rule_based_supported,
)
from evals.judge_jev import JevSupportJudge
from evals.judge_port import JudgeUnavailable, SupportJudge, SupportJudgement, Zone

RESULT_FILE = PROJECT_ROOT / "evals" / "fixtures" / "judge_calibration.json"
EXAMPLES_MAX = 5
CLAIM_PREVIEW_CHARS = 160
DAMAGED_KINDS = (Kind.NUMBER_CHANGED, Kind.WRONG_EVIDENCE, Kind.INVENTED_FACT)


@dataclass(frozen=True)
class Outcome:
    """One item with what the judge said (``None`` when it was unavailable)."""

    item: CalibrationItem
    judgement: SupportJudgement | None


async def judge_items(judge: SupportJudge, items: Sequence[CalibrationItem]) -> list[Outcome]:
    """Ask the judge about every item. An unavailable judge gives ``None``, not an error."""

    async def one(item: CalibrationItem) -> Outcome:
        try:
            return Outcome(item, await judge.judge(item.claim, item.evidence))
        except JudgeUnavailable:
            return Outcome(item, None)

    return list(await asyncio.gather(*(one(i) for i in items)))


def _share(part: int, whole: int) -> float | None:
    return part / whole if whole else None


def _flagged(o: Outcome) -> bool:
    return o.judgement is not None and o.judgement.zone is not Zone.BACKED


def _tally(outcomes: Sequence[Outcome]) -> dict[str, Any]:
    answered = [o for o in outcomes if o.judgement is not None]
    flagged = sum(1 for o in answered if _flagged(o))
    hard = sum(1 for o in answered if o.judgement and o.judgement.zone is Zone.NOT_BACKED)
    return {
        "items": len(outcomes),
        "answered": len(answered),
        "unavailable": len(outcomes) - len(answered),
        "flagged": flagged,
        "not_backed": hard,
        "review": flagged - hard,
        "flag_rate": _share(flagged, len(answered)),
    }


def _example(o: Outcome) -> dict[str, Any]:
    j = o.judgement
    return {
        "item": o.item.item_id,
        "kind": o.item.kind.value,
        "claim": o.item.claim[:CLAIM_PREVIEW_CHARS],
        "p_supports": None if j is None else round(j.p_supports, 4),
        "zone": None if j is None else j.zone.value,
    }


def score_judge(
    outcomes: Sequence[Outcome], judge_cfg: JudgeConfig, epsilon: float
) -> dict[str, Any]:
    """Score the judge and compare it with the rule-based check.

    Args:
        outcomes: Every calibration item with the judge's answer.
        judge_cfg: Supplies the trust marks.
        epsilon: Number slack of the rule-based check.

    Returns:
        Per-kind tallies, the headline ``catch_rate`` and ``false_alarm_rate``, whether each
        passes its mark, the rule-based catch rate per kind, and a few example misses.
    """
    clean = [o for o in outcomes if o.item.kind is Kind.CLEAN]
    damaged = [o for o in outcomes if o.item.kind is not Kind.CLEAN]
    per_kind = {k.value: _tally([o for o in outcomes if o.item.kind is k]) for k in Kind}
    damaged_tally, clean_tally = _tally(damaged), _tally(clean)
    rule_catch: dict[str, float | None] = {}
    for kind in DAMAGED_KINDS:
        group = [o for o in damaged if o.item.kind is kind]
        caught = sum(
            1
            for o in group
            if rule_based_supported(o.item.claim, o.item.evidence, epsilon) is False
        )
        rule_catch[kind.value] = _share(caught, len(group))
    catch, false_alarm = damaged_tally["flag_rate"], clean_tally["flag_rate"]
    marks = judge_cfg.targets
    return {
        "per_kind": per_kind,
        "catch_rate": catch,
        "false_alarm_rate": false_alarm,
        "catch_passes": catch is not None and catch >= marks.catch_rate_min,
        "false_alarm_passes": false_alarm is not None and false_alarm <= marks.false_alarm_max,
        "rule_based_catch_rate": rule_catch,
        "missed": [_example(o) for o in damaged if o.judgement and not _flagged(o)][:EXAMPLES_MAX],
        "false_alarms": [_example(o) for o in clean if _flagged(o)][:EXAMPLES_MAX],
    }


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def render(summary: dict[str, Any], marks: Any) -> str:
    """Plain-text report of a calibration."""
    lines = ["kind              items  flagged  not backed  review  unavailable  rule-based catch"]
    for kind, t in summary["per_kind"].items():
        rule = summary["rule_based_catch_rate"].get(kind)
        lines.append(
            f"{kind:<16} {t['items']:>6} {t['flagged']:>8} {t['not_backed']:>11} {t['review']:>7} "
            f"{t['unavailable']:>12}  {_pct(rule) if kind != Kind.CLEAN.value else '-'}"
        )
    ok = lambda passed: "PASS" if passed else "FAIL"  # noqa: E731
    catch, alarm = _pct(summary["catch_rate"]), _pct(summary["false_alarm_rate"])
    lines += [
        "",
        f"catch rate        {catch}  (mark {marks.catch_rate_min:.0%})  "
        f"{ok(summary['catch_passes'])}",
        f"false alarm rate  {alarm}  (mark at most {marks.false_alarm_max:.0%})  "
        f"{ok(summary['false_alarm_passes'])}",
    ]
    for title, key in (
        ("Damaged but passed as backed", "missed"),
        ("Clean but flagged", "false_alarms"),
    ):
        if summary[key]:
            lines += ["", f"{title}:"]
            lines += [
                f"  {e['item']} p_supports={e['p_supports']} {e['claim']}" for e in summary[key]
            ]
    return "\n".join(lines)


async def _load_materials(
    settings: EvalsSettings, run_id: str | None
) -> tuple[str, list[CaseMaterial]]:
    """Read finished cases' reports and evidence from the database (read-only)."""
    client: AsyncMongoClient[Any] = AsyncMongoClient(
        settings.mongo_uri.get_secret_value(), tz_aware=True
    )
    try:
        db = client[settings.mongo_db_name]
        evals, reports, evidence = (
            MongoEvalRepository(db),
            MongoReportRepository(db),
            MongoEvidenceRepository(db),
        )
        if run_id is None:
            runs = [
                r
                for r in await evals.list_runs()
                if r.get("mode") == "fallback" and r.get("status") == "completed"
            ]
            if not runs:
                raise SystemExit(
                    "no completed fallback eval run found; run uv run evals --mode fallback first"
                )
            run_id = str(runs[0]["id"])
        results = [
            r
            for r in await evals.results(run_id)
            if r.get("error") is None and r.get("case_run_id")
        ]

        async def one(r: dict[str, Any]) -> CaseMaterial | None:
            report = await reports.latest_for_run(r["case_id"], r["case_run_id"])
            ledger = await evidence.for_run(r["case_id"], r["case_run_id"])
            return (
                CaseMaterial(r["case_id"], report, {e["id"]: e for e in ledger}) if report else None
            )

        found = await asyncio.gather(*(one(r) for r in results))
        return run_id, [m for m in found if m is not None]
    finally:
        await client.close()


def _write_record(path: Path, record: dict[str, Any]) -> None:
    """Save the calibration result as JSON (run in a thread: it is blocking file I/O)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


async def run(run_id: str | None, save: Path | None) -> int:
    """Build the set, judge it, score it, print and save. Returns a process exit code."""
    settings = EvalsSettings()
    if settings.jev_api_key is None:
        print("JEV_API_KEY is not set in .env, so the judge cannot run.")
        return 2
    cfg = load_evals_config(settings.config_dir)
    source_run, materials = await _load_materials(settings, run_id)
    items = build_items(
        materials,
        cfg.judge.calibration,
        cfg.claim_support.policy_sections,
        cfg.claim_support.number_epsilon,
    )
    print(f"source run {source_run}: {len(materials)} cases, {len(items)} calibration sentences")
    judge = JevSupportJudge(cfg.judge, settings.jev_api_key.get_secret_value())
    try:
        outcomes = await judge_items(judge, items)
    finally:
        await judge.aclose()
    summary = score_judge(outcomes, cfg.judge, cfg.claim_support.number_epsilon)
    if save is not None:
        record = {
            "source_run": source_run,
            "model": cfg.judge.model,
            "prompt_version": cfg.judge.prompt_version,
            **summary,
        }
        await asyncio.to_thread(_write_record, save, record)
    print(render(summary, cfg.judge.targets))
    if save is not None:
        print(f"\nsaved {save}")
    return 0 if summary["catch_passes"] and summary["false_alarm_passes"] else 1


def main() -> None:
    """Entry point for ``uv run judge-calibrate``."""
    parser = argparse.ArgumentParser(
        prog="judge-calibrate", description="Test the AI judge on damaged and clean sentences."
    )
    parser.add_argument(
        "--run", help="eval run to take reports from (default: newest completed rule-based run)"
    )
    parser.add_argument(
        "--no-save", action="store_true", help="do not write evals/fixtures/judge_calibration.json"
    )
    args = parser.parse_args()
    configure_logging("WARNING")
    # The report holds the rupee sign; a Windows console may default to a narrower encoding.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    raise SystemExit(asyncio.run(run(args.run, None if args.no_save else RESULT_FILE)))


if __name__ == "__main__":
    main()

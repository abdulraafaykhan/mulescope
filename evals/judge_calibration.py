"""Can the judge be trusted? Test it on sentences whose right answer we know.

``uv run judge-calibrate --judge typesafe`` (or ``codiv``) takes real reports from a finished
eval run (read-only), builds the clean and damaged set in ``evals/judge_damage.py``, asks the
judge about every sentence, marks it in ``evals/judge_scoring.py`` and saves the result as
``evals/fixtures/judge_calibration_<judge>.json``.

Both judges are marked on the same sentences (same source run, same seed), so their results
can be compared side by side; the ``fingerprint`` in each file proves it.

The judge is only used for measuring after it passes the marks (``judge.targets`` in
``config/evals.yaml``). Nothing here writes to the database.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pymongo import AsyncMongoClient

from backend.app.core.evals_config import load_evals_config
from backend.app.core.logging import configure_logging
from backend.app.core.settings import PROJECT_ROOT, EvalsSettings
from backend.app.repositories.mongo.investigation_repos import (
    MongoEvalRepository,
    MongoEvidenceRepository,
    MongoReportRepository,
)
from evals.judge_damage import CaseMaterial, Kind, build_items
from evals.judge_jev import JevSupportJudge
from evals.judge_scoring import judge_items, score_judge

FIXTURE_DIR = PROJECT_ROOT / "evals" / "fixtures"
RESULT_FILE = "judge_calibration_{provider}.json"
NO_KEY_EXIT = 2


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
    speed = summary["speed"]
    lines += [
        "",
        f"catch rate        {catch}  (mark {marks.catch_rate_min:.0%})  "
        f"{ok(summary['catch_passes'])}",
        f"false alarm rate  {alarm}  (mark at most {marks.false_alarm_max:.0%})  "
        f"{ok(summary['false_alarm_passes'])}",
        f"speed             {speed['latency_ms_p50']} ms typical, "
        f"{speed['latency_ms_p95']} ms slow, {speed['tokens_in_per_call']} tokens a call",
        f"same set          fingerprint {summary['fingerprint']}",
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
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")


async def run(provider: str | None, run_id: str | None, save: bool) -> int:
    """Build the set, judge it, score it, print and save. Returns a process exit code."""
    settings = EvalsSettings()
    cfg = load_evals_config(settings.config_dir)
    name = provider or cfg.judge.default_provider
    if name not in cfg.judge.providers:
        print(f"unknown judge {name!r}; choose one of {', '.join(sorted(cfg.judge.providers))}")
        return NO_KEY_EXIT
    service = cfg.judge.provider(name)
    key = settings.judge_key(name)
    if key is None:
        print(f"No key for {service.label} in .env, so this judge cannot run.")
        return NO_KEY_EXIT
    source_run, materials = await _load_materials(settings, run_id)
    items = build_items(
        materials,
        cfg.judge.calibration,
        cfg.claim_support.policy_sections,
        cfg.claim_support.number_epsilon,
    )
    print(
        f"{service.label}: source run {source_run}, {len(materials)} cases, {len(items)} sentences"
    )
    judge = JevSupportJudge(cfg.judge, key.get_secret_value(), provider=name)
    try:
        outcomes = await judge_items(judge, items)
    finally:
        await judge.aclose()
    summary = score_judge(outcomes, cfg.judge, cfg.claim_support.number_epsilon)
    path = FIXTURE_DIR / RESULT_FILE.format(provider=name)
    if save:
        record = {
            "provider": name,
            "label": service.label,
            "model": service.model,
            "prompt_version": cfg.judge.prompt_version,
            "source_run": source_run,
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            **summary,
        }
        await asyncio.to_thread(_write_record, path, record)
    print(render(summary, cfg.judge.targets))
    if save:
        print(f"\nsaved {path}")
    return 0 if summary["catch_passes"] and summary["false_alarm_passes"] else 1


def main() -> None:
    """Entry point for ``uv run judge-calibrate``."""
    parser = argparse.ArgumentParser(
        prog="judge-calibrate", description="Test the AI judge on damaged and clean sentences."
    )
    parser.add_argument("--judge", help="typesafe or codiv (default: the one set in config)")
    parser.add_argument(
        "--run", help="eval run to take reports from (default: newest completed rule-based run)"
    )
    parser.add_argument("--no-save", action="store_true", help="do not write the result file")
    args = parser.parse_args()
    configure_logging("WARNING")
    # The report holds the rupee sign; a Windows console may default to a narrower encoding.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    raise SystemExit(asyncio.run(run(args.judge, args.run, not args.no_save)))


if __name__ == "__main__":
    main()

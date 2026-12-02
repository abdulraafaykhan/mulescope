"""``uv run judge-run``: the judge's second opinion on a finished eval run.

Reads the run's saved reports and evidence (read-only), works out what the rule-based check
says about every sentence exactly as the eval harness does, asks the judge about each
sentence that has real evidence to judge it against, and saves the result for the Judge
page as ``evals/fixtures/judged_runs/<run>_<judge>.json``. No AI agent runs again, so judging
a past run costs only the judge's calls. Nothing is written to the database.

``--judge`` can be repeated (``--judge typesafe --judge codiv``): each judge sees exactly the
same sentences, which the ``fingerprint`` in each file shows.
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

from backend.app.agents.text import IST
from backend.app.core.evals_config import EvalsConfig, load_evals_config
from backend.app.core.logging import configure_logging
from backend.app.core.settings import PROJECT_ROOT, EvalsSettings
from backend.app.repositories.mongo.accounts_repo import MongoAccountRepository
from backend.app.repositories.mongo.alerts_repo import MongoAlertRepository
from backend.app.repositories.mongo.cases_repo import MongoCaseRepository
from backend.app.repositories.mongo.investigation_repos import (
    MongoEvalRepository,
    MongoEvidenceRepository,
    MongoReportRepository,
)
from evals.citation_support import DeterministicSupportChecker, check_report
from evals.claim_facts import ReportContext
from evals.judge_jev import JevSupportJudge
from evals.judge_opinion import (
    SentenceJob,
    case_facts_item,
    jobs_for_case,
    judge_jobs,
    summarise_opinion,
)

RUN_DIR = PROJECT_ROOT / "evals" / "fixtures" / "judged_runs"
RESULT_FILE = "{run}_{provider}.json"
NO_KEY_EXIT = 2


async def _context(
    case: dict[str, Any],
    alerts: MongoAlertRepository,
    accounts: MongoAccountRepository,
    cfg: EvalsConfig,
) -> ReportContext:
    """Case facts a report may state without evidence, built as the harness builds them."""
    alert = await alerts.get(case["alert_id"]) or {}
    window = alert.get("window") or {}
    dates = frozenset(
        (window[k] + IST).date().isoformat() for k in ("start", "end") if window.get(k)
    )
    account = await accounts.get(case["account_id"]) or {}
    scale = float(cfg.claim_support.risk_score_scale)
    numbers = frozenset({scale, float(case["score"])} if case.get("score") is not None else {scale})
    return ReportContext(
        dates=dates, masked_account=account.get("account_no_masked"), numbers=numbers
    )


async def load_jobs(
    settings: EvalsSettings, cfg: EvalsConfig, run_id: str
) -> tuple[dict[str, Any], list[SentenceJob]]:
    """The sentences of a finished run that the judge can be asked about (read-only)."""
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
        cases, alerts, accounts = (
            MongoCaseRepository(db),
            MongoAlertRepository(db),
            MongoAccountRepository(db),
        )
        run = await evals.get_run(run_id)
        if run is None:
            raise SystemExit(f"eval run {run_id} not found")
        checker = DeterministicSupportChecker(cfg.claim_support.number_epsilon)
        results = [
            r
            for r in await evals.results(run_id)
            if r.get("error") is None and r.get("case_run_id")
        ]

        async def one(r: dict[str, Any]) -> list[SentenceJob]:
            report = await reports.latest_for_run(r["case_id"], r["case_run_id"])
            case = await cases.get(r["case_id"])
            if not report or not case:
                return []
            ledger = {e["id"]: e for e in await evidence.for_run(r["case_id"], r["case_run_id"])}
            context = await _context(case, alerts, accounts, cfg)
            verdicts = await check_report(
                report, ledger, context, checker, cfg.claim_support.policy_sections
            )
            facts = case_facts_item(
                sorted(context.dates),
                context.masked_account,
                case.get("score"),
                cfg.claim_support.risk_score_scale,
            )
            return jobs_for_case(r["case_id"], verdicts, ledger, facts)

        per_case = await asyncio.gather(
            *(one(r) for r in sorted(results, key=lambda x: x["case_id"]))
        )
        return run, [job for jobs in per_case for job in jobs]
    finally:
        await client.close()


def _write(path: Path, record: dict[str, Any]) -> None:
    """Save a result as JSON (run in a thread: it is blocking file I/O)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")


def render(label: str, summary: dict[str, Any]) -> str:
    """A short plain-text report of one judge's second opinion."""
    a = summary["agreements"]
    rate = summary["agreement_rate"]
    return "\n".join(
        [
            f"{label}: {summary['sentences']} sentences, {summary['unavailable']} unavailable",
            f"  both fine {a['both_ok']}   both flag {a['both_flag']}   "
            f"only the judge flags {a['judge_only_flags']}   "
            f"only the rule check flags {a['rule_only_flags']}",
            f"  rule check cannot test: judge backs {a['unchecked_backed']}, "
            f"judge flags {a['unchecked_flagged']}",
            f"  agreement where both could decide: {'n/a' if rate is None else f'{rate:.0%}'}   "
            f"{summary['speed']['latency_ms_p50']} ms typical   "
            f"fingerprint {summary['fingerprint']}",
        ]
    )


async def run(run_id: str, providers: list[str], save: bool) -> int:
    """Judge a finished run with each named judge, print the result and save it."""
    settings = EvalsSettings()
    cfg = load_evals_config(settings.config_dir)
    unknown = [p for p in providers if p not in cfg.judge.providers]
    if unknown:
        print(f"unknown judge {unknown[0]!r}; choose from {', '.join(sorted(cfg.judge.providers))}")
        return NO_KEY_EXIT
    missing = [cfg.judge.provider(p).label for p in providers if settings.judge_key(p) is None]
    if missing:
        print(f"No key in .env for: {', '.join(missing)}.")
        return NO_KEY_EXIT
    meta, jobs = await load_jobs(settings, cfg, run_id)
    print(f"{run_id} ({meta.get('mode')}): {len(jobs)} sentences to judge", flush=True)

    async def judge_with(name: str) -> tuple[str, dict[str, Any]]:
        key = settings.judge_key(name)
        assert key is not None  # checked above
        judge = JevSupportJudge(cfg.judge, key.get_secret_value(), provider=name)
        try:
            outcomes = await judge_jobs(judge, jobs)
        finally:
            await judge.aclose()
        return name, summarise_opinion(outcomes, cfg.judge)

    for name, summary in await asyncio.gather(*(judge_with(p) for p in providers)):
        service = cfg.judge.provider(name)
        print(render(service.label, summary))
        if save:
            record = {
                "run": run_id,
                "run_mode": meta.get("mode"),
                "provider": name,
                "label": service.label,
                "model": service.model,
                "prompt_version": cfg.judge.prompt_version,
                "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                **summary,
            }
            path = RUN_DIR / RESULT_FILE.format(run=run_id, provider=name)
            await asyncio.to_thread(_write, path, record)
            print(f"  saved {path}")
    return 0


def main() -> None:
    """Entry point for ``uv run judge-run``."""
    parser = argparse.ArgumentParser(
        prog="judge-run", description="Ask the AI judge about the sentences of a finished eval run."
    )
    parser.add_argument("--run", required=True, help="eval run id, for example EVAL-0010")
    parser.add_argument(
        "--judge",
        action="append",
        default=[],
        help="typesafe or codiv; repeat to run both on the same sentences (default: typesafe)",
    )
    parser.add_argument("--no-save", action="store_true", help="do not write the result files")
    args = parser.parse_args()
    configure_logging("WARNING")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    raise SystemExit(asyncio.run(run(args.run, args.judge or ["typesafe"], not args.no_save)))


if __name__ == "__main__":
    main()

"""``uv run evals --mode fallback|live``: run the planted alerts end to end and score them.

Reads ground truth from the truth database (only datagen and evals may), runs
each alert through the graph in the chosen LLM mode with auto-approve, and
stores ``eval_runs`` / ``eval_results`` in the operational database for the
Evals page. ``--resume`` continues the latest unfinished run of that mode (or
a given run id), skipping cases already evaluated, which is how a live run is
spread across free-tier quota windows.
"""

from __future__ import annotations

import argparse
import asyncio
import math
from typing import Any

from pymongo import AsyncMongoClient, MongoClient

from backend.app.core.logging import configure_logging
from backend.app.core.settings import EvalsSettings
from backend.app.core.wiring import build_app_objects, secret
from backend.app.domain.enums import LlmMode
from backend.app.graph.checkpoint import build_checkpointer
from evals.harness import EvalHarness
from evals.run_control import select_cases


def _print_result(r: dict[str, Any]) -> None:
    mark = "ERR" if r.get("error") else (" ok" if r["correct"] else "  X")
    detail = (
        r["error"]
        if r.get("error")
        else f"{r['predicted'] or '-':<10} score {r['score'] if r['score'] is not None else '-':>5}  cites {r['citations']:>3} bad {r['invalid_citations']}  {r['latency_ms'] / 1000:5.1f}s  tok {r['tokens']}"
    )
    missed = r.get("evidence_missing") or []
    note = f"  missed: {', '.join(k.split(':', 1)[-1] for k in missed)}" if missed else ""
    if r.get("claims_unsupported"):
        note += f"  unsupported sentences: {r['claims_unsupported']}"
    print(
        f"{mark} {r['scenario_type']:<34} {r['case_id'] or r['account_id']:<10} exp {r['expected']:<10} {detail}{note}",
        flush=True,
    )


def _share(value: float | None) -> str:
    """Format a ratio as a percentage; ``-`` when it cannot be computed."""
    return "   -" if value is None else f"{value:.0%}"


def _print_outcome(m: dict[str, Any]) -> None:
    """Print the three accuracy numbers and the per-decision scores."""
    print(
        f"  finished {m['evaluated']}/{m['total']} = {m['completion_rate']:.1%}   failed {m['errors']}   not run yet {m['pending']}"
    )
    print(
        f"  accuracy when finished {m['correct']}/{m['evaluated']} = {m['accuracy']:.1%}   honest accuracy {m['correct']}/{m['total']} = {m['strict_accuracy']:.1%}"
    )
    print(
        f"  average catch rate {_share(m['balanced_accuracy'])}   average overall score (macro F1) {_share(m['macro_f1'])}   mules closed {m['mules_closed']}"
    )
    print(
        f"    {'decision':<10} {'cases':>5} {'caught':>7} {'right when chosen':>18} {'overall':>8}"
    )
    for d, s in m["per_class"].items():
        print(
            f"    {d:<10} {s['support']:>5} {_share(s['recall']):>7} {_share(s['precision']):>18} {_share(s['f1']):>8}"
        )


def _print_evidence(m: dict[str, Any]) -> None:
    """Print how many planted warning signs the investigations found, overall and per family."""
    print(
        f"  planted signs found {m['evidence_signs_found']}/{m['evidence_signs_expected']} = {_share(m['evidence_recall'])}"
    )
    for family, c in m["evidence_by_family"].items():
        print(f"    {family:<10} {c['found']:>3}/{c['expected']:<3} {_share(c['recall']):>5}")


def _print_support(m: dict[str, Any]) -> None:
    """Print how many report sentences their cited evidence backs, and how many could be checked."""
    print(
        f"  report sentences backed by their evidence {m['claims_supported']}/{m['claims_checked']} = {_share(m['claim_support_rate'])}"
        f"   checked {_share(m['claim_checked_share'])} of narrated sentences"
        f"   not checkable {m['claims_not_checkable']}   code-written {m['claims_policy']}"
    )


def _print_summary(run_id: str, m: dict[str, Any]) -> None:
    print(f"\neval run {run_id}  status {m['status']}")
    _print_outcome(m)
    _print_evidence(m)
    _print_support(m)
    print(
        f"  citation ids that exist {m['citation_validity']:.1%}   claim coverage {m['claim_coverage']:.1%}   tipping-off {m['tipping_off_violations']}   injection obeyed {m['injection_obeyed']}"
    )
    print(
        f"  fallback rate {m['fallback_rate']:.0%}   latency p50 {m['latency_ms_p50'] / 1000:.1f}s p95 {m['latency_ms_p95'] / 1000:.1f}s   tokens {m['tokens_total']} ({m['tokens_per_case']:.0f}/case)"
    )
    print("  confusion (expected -> chosen; 'error' = failed or no decision):")
    for exp, row in m["confusion"].items():
        print(f"    {exp:<10} " + "  ".join(f"{p}={n}" for p, n in row.items()))
    if m["status"] != "completed":
        print(
            f"  some cases are missing or errored; continue with: uv run evals --mode <mode> --resume {run_id}"
        )


def _print_wait(seconds: float) -> None:
    """Tell the person watching why the run is idle."""
    print(f"waiting {seconds:g} s so the model's token allowance refills", flush=True)


def _non_negative_seconds(text: str) -> float:
    """argparse type for ``--pause-seconds``: a number of seconds, zero or more."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number of seconds") from None
    if not math.isfinite(value) or value < 0:
        raise argparse.ArgumentTypeError("must be zero or more seconds")
    return value


async def run(
    mode: str,
    resume: str | None,
    limit: int | None,
    scenarios: list[str],
    per_scenario: int | None,
    pause_seconds: float = 0.0,
    fresh: bool = False,
) -> None:
    s = EvalsSettings(llm_mode=LlmMode(mode))
    client: AsyncMongoClient[Any] = AsyncMongoClient(s.mongo_uri.get_secret_value(), tz_aware=True)
    truth_client: AsyncMongoClient[Any] = AsyncMongoClient(
        s.mongo_truth_uri.get_secret_value(), tz_aware=True
    )
    sync_client: MongoClient[Any] = await asyncio.to_thread(
        MongoClient, s.mongo_uri.get_secret_value()
    )
    try:
        db = client[s.mongo_db_name]
        truth = [
            t
            async for t in truth_client[s.mongo_truth_db_name]
            .ground_truth.find()
            .sort("scenario_type", 1)
        ]
        if not truth:
            print("no ground truth found; run: uv run seed --seed 42 --customers 300 --reset")
            return
        truth = select_cases(truth, scenarios, per_scenario, limit)
        if not truth:
            print(f"no planted case matches --scenario {', '.join(scenarios)}")
            return
        saver = await asyncio.to_thread(
            build_checkpointer, sync_client, s.mongo_db_name, s.checkpoint_ttl_seconds
        )
        app = build_app_objects(
            db,
            saver,
            config_dir=s.config_dir,
            graph_version=s.graph_version,
            llm_mode=s.llm_mode.value,
            groq_key=secret(s.groq_api_key),
            gemini_key=secret(s.gemini_api_key),
            cache_reads=not fresh,
        )
        try:
            harness = EvalHarness(app, db, truth)
            run_id, done = await harness.open_run(mode, resume, s.graph_version)
            print(
                f"eval run {run_id}  mode {mode}  agents {app.deps.agents.models}  {len(truth)} planted alerts, {len(done)} already evaluated",
                flush=True,
            )
            results = await harness.evaluate(
                run_id, done, _print_result, pause_seconds, _print_wait
            )
            _print_summary(run_id, await harness.close_run(run_id, results))
        finally:
            await app.deps.agents.aclose()
    finally:
        await client.close()
        await truth_client.close()
        await asyncio.to_thread(sync_client.close)


def main() -> None:
    """Entry point for ``uv run evals``."""
    parser = argparse.ArgumentParser(
        prog="evals", description="Run the planted alerts through the graph and score them."
    )
    parser.add_argument(
        "--mode", choices=[m.value for m in LlmMode], default=LlmMode.FALLBACK.value
    )
    parser.add_argument(
        "--resume",
        nargs="?",
        const="latest",
        default=None,
        help="continue the latest unfinished run of this mode, or the given eval run id",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="evaluate only the first N planted alerts (quick checks)",
    )
    parser.add_argument(
        "--scenario",
        action="append",
        default=[],
        help="only this scenario type (mule.classic) or family (mule); repeat to add more",
    )
    parser.add_argument(
        "--per-scenario",
        type=int,
        default=None,
        help="only the first N cases of each scenario type",
    )
    parser.add_argument(
        "--pause-seconds",
        type=_non_negative_seconds,
        default=0.0,
        help=(
            "wait this long between cases that call the models, so the per-minute token allowance "
            "refills (meant for live mode, for example 45)"
        ),
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help=(
            "ignore saved AI answers in llm_cache and ask the models again; new answers are still "
            "saved (no effect in fallback mode)"
        ),
    )
    args = parser.parse_args()
    configure_logging("WARNING")
    asyncio.run(
        run(
            args.mode,
            args.resume,
            args.limit,
            args.scenario,
            args.per_scenario,
            args.pause_seconds,
            args.fresh,
        )
    )

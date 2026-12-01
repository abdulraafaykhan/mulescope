"""Slow pipeline test: seed a fresh database, run all 40 planted cases, compare with the baseline.

What it does, on temporary databases (``mst_...`` and ``mstt_...``, dropped
afterwards; your real ``mulescope`` databases are never touched):

1. generates the dataset with the same seed and size as the real one (the
   generator draws random numbers in sequence, so a smaller dataset would
   produce different cases and different numbers);
2. loads it, raises the alerts, and runs every planted case through the full
   investigation in fallback mode, exactly like ``uv run evals --mode fallback``;
3. scores the run and compares the stable numbers with ``evals/fixtures``.

It takes several minutes and writes to MongoDB, so it only runs on request::

    uv run pytest -m slow

If it fails, read the listed differences. If the change was intended, run
``uv run evals --mode fallback`` and then ``uv run eval-baseline`` to accept it.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest
import pytest_asyncio
from pymongo import AsyncMongoClient, MongoClient

from backend.app.core.config_files import load_scenarios_config
from backend.app.core.settings import ApiSettings, DatagenSettings
from backend.app.core.wiring import build_app_objects
from backend.app.graph.checkpoint import build_checkpointer
from datagen.seed import _load, generate
from evals.baseline import comparable, differences, load_baseline
from evals.harness import EvalHarness
from tests.conftest import TestDbNames

pytestmark = [
    pytest.mark.integration,
    pytest.mark.slow,
    pytest.mark.asyncio(loop_scope="module"),
]

SEED = 42
CUSTOMERS = 300
"""Same as the README's ``uv run seed --seed 42 --customers 300``."""


@dataclass(frozen=True)
class PipelineRun:
    """What the fresh run produced."""

    metrics: dict[str, Any]
    results: list[dict[str, Any]]


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def pipeline_run(
    test_datagen_settings: DatagenSettings,
    test_api_settings: ApiSettings,
    test_db_names: TestDbNames,
    test_db: Any,
    truth_test_db: Any,
) -> AsyncIterator[PipelineRun]:
    """Seed the temporary databases and evaluate every planted case once for the module.

    ``test_db`` and ``truth_test_db`` are requested so the databases are dropped
    when the module ends, even if this fixture fails half way.
    """
    settings = test_datagen_settings
    params = load_scenarios_config(settings.config_dir)
    ctx, ledger, _ = await asyncio.to_thread(generate, SEED, CUSTOMERS, settings, params)
    await _load(ctx, ledger, settings, False, SEED, params["dataset"]["batch_size"])

    # tz_aware clients, as the evals CLI uses: the investigation expects timezone-aware times.
    client: AsyncMongoClient[Any] = AsyncMongoClient(
        settings.mongo_uri.get_secret_value(), tz_aware=True
    )
    truth_client: AsyncMongoClient[Any] = AsyncMongoClient(
        settings.mongo_truth_uri.get_secret_value(), tz_aware=True
    )
    sync_client: MongoClient[Any] = await asyncio.to_thread(
        MongoClient, settings.mongo_uri.get_secret_value()
    )
    app = None
    try:
        db = client[test_db_names.operational]
        truth = [
            t
            async for t in truth_client[test_db_names.truth]["ground_truth"]
            .find()
            .sort("scenario_type", 1)
        ]
        saver = await asyncio.to_thread(
            build_checkpointer,
            sync_client,
            test_db_names.operational,
            test_api_settings.checkpoint_ttl_seconds,
        )
        app = build_app_objects(
            db,
            saver,
            config_dir=settings.config_dir,
            graph_version=test_api_settings.graph_version,
            llm_mode="fallback",
        )
        harness = EvalHarness(app, db, truth)
        run_id, done = await harness.open_run("fallback", None, test_api_settings.graph_version)
        results = await harness.evaluate(run_id, done, lambda _result: None)
        metrics = await harness.close_run(run_id, results)
        yield PipelineRun(metrics=metrics, results=results)
    finally:
        if app is not None:
            await app.deps.agents.aclose()
        await client.close()
        await truth_client.close()
        await asyncio.to_thread(sync_client.close)


async def test_every_planted_case_was_investigated(pipeline_run: PipelineRun) -> None:
    failed = [(r["case_id"], r["error"]) for r in pipeline_run.results if r["error"]]
    assert failed == []
    assert len(pipeline_run.results) == 40


async def test_numbers_match_the_saved_baseline(pipeline_run: PipelineRun) -> None:
    baseline, _ = load_baseline()
    found = differences(comparable(pipeline_run.metrics), baseline["metrics"])
    assert found == [], "numbers moved from the baseline:\n" + "\n".join(found)

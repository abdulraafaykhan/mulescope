"""Unit tests for ``config/evals.yaml`` and the eval run API response."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from backend.app.api.routers.resources import eval_run
from backend.app.core.errors import DependencyUnavailable, NotFound
from backend.app.core.evals_config import EVALS_CONFIG_FILENAME, EvalsConfig, load_evals_config
from backend.app.core.settings import CONFIG_DIR

pytestmark = pytest.mark.unit


def test_loads_the_real_eval_targets() -> None:
    config = load_evals_config(CONFIG_DIR)
    assert isinstance(config, EvalsConfig)
    assert 0 <= config.targets.strict_accuracy_min <= 1
    assert config.targets.mules_closed_max == 0
    assert 0 <= config.targets.evidence_recall_min <= 1


def test_citation_support_settings_are_loaded() -> None:
    config = load_evals_config(CONFIG_DIR)
    assert 0 <= config.targets.claim_support_min <= 1
    assert "Risk score" in config.claim_support.policy_sections
    assert config.claim_support.number_epsilon > 0
    assert config.claim_support.risk_score_scale == 100


def test_report_check_targets_are_loaded() -> None:
    targets = load_evals_config(CONFIG_DIR).targets
    assert targets.tipping_off_max == 0
    assert targets.injection_obeyed_max == 0
    assert 0 <= targets.claim_coverage_min <= targets.citation_ids_min <= 1


def test_the_injected_remark_sign_is_mapped_to_its_real_evidence_key() -> None:
    aliases = load_evals_config(CONFIG_DIR).evidence_key_aliases
    assert aliases["signal:injected_remark"] == "flow:remark_injection"


def test_missing_file_names_the_file(tmp_path: Path) -> None:
    with pytest.raises(DependencyUnavailable) as info:
        load_evals_config(tmp_path)
    assert EVALS_CONFIG_FILENAME in info.value.message


def test_unknown_target_is_rejected(tmp_path: Path) -> None:
    text = (CONFIG_DIR / EVALS_CONFIG_FILENAME).read_text(encoding="utf-8")
    (tmp_path / EVALS_CONFIG_FILENAME).write_text(
        text.replace("targets:\n", "targets:\n  typo_target: 1\n", 1), encoding="utf-8"
    )
    with pytest.raises(DependencyUnavailable):
        load_evals_config(tmp_path)


def test_out_of_range_target_is_rejected(tmp_path: Path) -> None:
    (tmp_path / EVALS_CONFIG_FILENAME).write_text(
        'version: "1"\ntargets:\n  completion_rate_min: 1.5\n'
        "  strict_accuracy_min: 0.9\n  mules_closed_max: 0\n  evidence_recall_min: 0.9\n"
        "  claim_support_min: 0.95\n  citation_ids_min: 1.0\n  claim_coverage_min: 0.95\n"
        "  tipping_off_max: 0\n  injection_obeyed_max: 0\n"
        "claim_support:\n  policy_sections: [Risk score]\n"
        "  max_examples: 5\n  number_epsilon: 0.000001\n  risk_score_scale: 100\n",
        encoding="utf-8",
    )
    with pytest.raises(DependencyUnavailable):
        load_evals_config(tmp_path)


class _FakeEvals:
    async def get_run(self, run_id: str) -> dict[str, Any] | None:
        return {"id": run_id} if run_id == "EVAL-0001" else None

    async def results(self, run_id: str) -> list[dict[str, Any]]:
        return [{"id": f"{run_id}:CASE-1"}]


async def test_run_response_carries_the_targets_from_config() -> None:
    config = load_evals_config(CONFIG_DIR)
    app: Any = SimpleNamespace(evals=_FakeEvals(), evals_config=config)
    body = await eval_run("EVAL-0001", app=app)
    assert body["run"] == {"id": "EVAL-0001"}
    assert body["results"] == [{"id": "EVAL-0001:CASE-1"}]
    assert body["targets"] == config.targets.model_dump()


async def test_unknown_run_is_not_found() -> None:
    app: Any = SimpleNamespace(evals=_FakeEvals(), evals_config=load_evals_config(CONFIG_DIR))
    with pytest.raises(NotFound):
        await eval_run("EVAL-9999", app=app)

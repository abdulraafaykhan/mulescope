"""Unit tests for loading ``config/llm.yaml`` and for the model routing in it.

Loading: the real file loads, and ``tmp_path`` copies cover missing and invalid
files. Routing: each Groq model has its own free-tier token allowance, so every
agent must name the other model as its backup, and both models need a price entry.

**Validates: Requirements 3.6, 3.7**
"""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.core.config_files import (
    LLM_CONFIG_FILENAME,
    load_llm_config,
)
from backend.app.core.errors import DependencyUnavailable
from backend.app.core.llm_config import AgentModelConfig, LlmConfig, LlmProvider
from backend.app.core.settings import CONFIG_DIR

pytestmark = pytest.mark.unit

SMALL = "openai/gpt-oss-20b"
LARGE = "openai/gpt-oss-120b"

# agent -> (first choice, backup)
EXPECTED_ROUTES = {
    "profiler": (SMALL, LARGE),
    "flow_analyst": (SMALL, LARGE),
    "narrative_writer": (SMALL, LARGE),
    "critic": (LARGE, SMALL),
}


# --- loading -------------------------------------------------------------------


def test_loads_llm_yaml() -> None:
    config = load_llm_config(CONFIG_DIR)
    assert isinstance(config, LlmConfig)
    assert config.version
    assert config.agents.narrative_writer.provider is LlmProvider.GROQ
    assert config.agents.profiler.provider is LlmProvider.GROQ
    assert config.cache_ttl_seconds == config.cache.ttl_days * 86400


def test_missing_file_raises_dependency_unavailable(tmp_path: Path) -> None:
    with pytest.raises(DependencyUnavailable) as info:
        load_llm_config(tmp_path)
    assert LLM_CONFIG_FILENAME in info.value.message
    assert info.value.detail == {"path": str(tmp_path / LLM_CONFIG_FILENAME)}


@pytest.mark.parametrize(
    "content",
    [
        "version: [unclosed",  # invalid YAML
        "- just\n- a list\n",  # not a mapping
        'version: "0.1.0"\n',  # missing required sections
    ],
    ids=["bad-yaml", "not-mapping", "schema-mismatch"],
)
def test_invalid_file_raises_dependency_unavailable(tmp_path: Path, content: str) -> None:
    (tmp_path / LLM_CONFIG_FILENAME).write_text(content, encoding="utf-8")
    with pytest.raises(DependencyUnavailable):
        load_llm_config(tmp_path)


def test_unknown_key_rejected(tmp_path: Path) -> None:
    text = (CONFIG_DIR / LLM_CONFIG_FILENAME).read_text(encoding="utf-8")
    (tmp_path / LLM_CONFIG_FILENAME).write_text(text + "\nunexpected: 1\n", encoding="utf-8")
    with pytest.raises(DependencyUnavailable):
        load_llm_config(tmp_path)


# --- routing -------------------------------------------------------------------


@pytest.fixture(scope="module")
def config() -> LlmConfig:
    return load_llm_config(CONFIG_DIR)


def _route(config: LlmConfig, agent: str) -> AgentModelConfig:
    route: AgentModelConfig = getattr(config.agents, agent)
    return route


@pytest.mark.parametrize("agent", list(EXPECTED_ROUTES))
def test_agent_has_expected_primary_and_backup(config: LlmConfig, agent: str) -> None:
    route = _route(config, agent)
    assert (route.model, route.fallback_model) == EXPECTED_ROUTES[agent]


@pytest.mark.parametrize("agent", list(EXPECTED_ROUTES))
def test_backup_differs_from_primary_on_same_provider(config: LlmConfig, agent: str) -> None:
    route = _route(config, agent)
    assert route.fallback_model is not None
    assert route.fallback_model != route.model
    # The client only retries within one provider, so both names must belong to it.
    assert route.provider.value == "groq"


@pytest.mark.parametrize("agent", list(EXPECTED_ROUTES))
def test_every_routed_model_has_a_price_entry(config: LlmConfig, agent: str) -> None:
    route = _route(config, agent)
    assert route.model in config.models
    assert route.fallback_model in config.models


def test_both_pools_carry_load(config: LlmConfig) -> None:
    primaries = {_route(config, a).model for a in EXPECTED_ROUTES}
    assert primaries == {SMALL, LARGE}

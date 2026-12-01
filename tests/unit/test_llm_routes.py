"""Unit tests for the model routing in ``config/llm.yaml``.

Each Groq model has its own free-tier token allowance, so every agent must name
the other model as its backup, and both models need a price entry.
"""

from __future__ import annotations

import pytest

from backend.app.core.config_files import load_llm_config
from backend.app.core.llm_config import AgentModelConfig, LlmConfig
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

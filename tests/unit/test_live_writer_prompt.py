"""The live narrative writer must give the model the case window in IST.

The rest of the report (and the template writer) shows IST dates. The window is
stored in UTC, where an IST midnight falls on the previous day, so cutting the
UTC text to ten characters made the AI write a window that started a day early
(17 Oct instead of 18 Oct). Found by the first live eval.
"""

from __future__ import annotations

from typing import Any

import pytest

from backend.app.agents.live_writers import LiveNarrativeWriter
from backend.app.core.config_files import load_llm_config
from backend.app.core.errors import LLMUnavailable
from backend.app.core.llm_config import AgentModelConfig
from backend.app.core.settings import CONFIG_DIR

pytestmark = pytest.mark.unit

# 18 Oct 00:00 IST is 17 Oct 18:30 UTC; 1 Nov 00:00 IST is 31 Oct 18:30 UTC.
WINDOW = {"start": "2026-10-17T18:30:00+00:00", "end": "2026-10-31T18:30:00+00:00"}


class _CapturingClient:
    """Stands in for the LLM client: records the message, then reports the AI as unavailable."""

    def __init__(self) -> None:
        self.user: str | None = None

    async def structured(
        self, route: AgentModelConfig, version: str, system: str, user: str, schema: Any
    ) -> Any:
        self.user = user
        raise LLMUnavailable("test: no model", detail={"errors": ["test: no model"]})


async def test_the_prompt_gives_the_window_in_ist_not_utc() -> None:
    client = _CapturingClient()
    route = load_llm_config(CONFIG_DIR).agents.narrative_writer
    writer = LiveNarrativeWriter(client, route, ["Who"], ["suspicious"])  # type: ignore[arg-type]
    evidence = [
        {
            "id": "EVD-000001",
            "key": "metric:inflow_total",
            "kind": "metric",
            "statement": "x",
            "data": {"value": 1000.0},
        }
    ]
    policy = {
        "disposition": "close",
        "score": 0.0,
        "fired_signals": [],
        "mitigators": [],
        "reasons": ["low score"],
        "typologies": [],
    }

    report, meta = await writer.run(
        evidence=evidence,
        policy=policy,
        actions=[],
        account={"account_no_masked": "XXXX0045"},
        customer={"kyc": {"name": "Test Customer"}},
        window=WINDOW,
        issues=[],
    )

    assert client.user is not None
    assert "Window 18 Oct 2026 to 01 Nov 2026." in client.user
    assert "2026-10-17" not in client.user
    # The AI was unavailable, so the template report is returned and says so.
    assert meta["fallback_used"] is True
    assert report["summary_md"]

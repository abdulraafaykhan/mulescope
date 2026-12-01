"""Shared HTTP contract: the error envelope, write-request bodies and system responses.

Kept separate from the service dataclasses so the HTTP contract can evolve on its
own. Observability responses are in ``schemas/observability.py``.

* Error envelope: returned by every failed request, produced only by
  ``api/error_handlers.py``. Shape: ``{"error": {"code", "message", "detail"}}``.
* Requests: bodies of the write endpoints (``routers/cases.py``, ``resources.py``).
* System: ``/health`` and ``/api/v1/config/public``, built by ``routers/system.py``.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# --- error envelope ------------------------------------------------------------


class ErrorBody(BaseModel):
    """Inner error object."""

    code: str
    message: str
    detail: Any | None = None


class ErrorEnvelope(BaseModel):
    """Outer error envelope."""

    error: ErrorBody


# --- requests ------------------------------------------------------------------


class DecisionRequest(BaseModel):
    """Analyst decision that resumes the paused graph."""

    decision: Literal["approve", "edit", "override", "request_more", "reject"]
    user_id: str = "analyst-1"
    role: Literal["analyst", "senior_reviewer"] = "analyst"
    reason: str | None = None
    override_disposition: Literal["close", "escalate", "str_draft"] | None = None
    edits: dict[str, Any] | None = Field(default=None, description="Edited report fields, e.g. summary_md")


class ActionPatch(BaseModel):
    """Per-action operation."""

    op: Literal["approve", "reject", "reverse"]
    user_id: str = "analyst-1"
    reason: str | None = None


# --- system responses ----------------------------------------------------------


class HealthResponse(BaseModel):
    """Body of ``GET /health``."""

    status: str
    db: str


class ProviderStatusOut(BaseModel):
    """Public status of one LLM provider. Never carries the key."""

    configured: bool
    active: bool


class PublicConfigResponse(BaseModel):
    """Body of ``GET /api/v1/config/public``."""

    llm_mode: str
    graph_version: str
    config_versions: dict[str, str]
    providers: dict[str, ProviderStatusOut]
    fallback_active: bool

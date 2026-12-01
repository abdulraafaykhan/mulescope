"""System routes: the root ``GET /health`` probe and ``GET /api/v1/config/public``.

``health_router`` is mounted at the root (operational probe, not versioned) by
``main.py``. ``config_router`` is mounted under ``/api/v1`` through ``API_ROUTERS``.
Both are thin: call ``SystemService`` and shape the response.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.app.api.deps import get_system_service
from backend.app.api.schemas.common import HealthResponse, ProviderStatusOut, PublicConfigResponse
from backend.app.services.system_service import SystemService

health_router = APIRouter(tags=["system"])
config_router = APIRouter(tags=["system"])


@health_router.get("/health", response_model=HealthResponse)
async def health(service: SystemService = Depends(get_system_service)) -> HealthResponse:
    """Ping MongoDB. A failed ping raises ``DependencyUnavailable`` -> 503."""
    result = await service.check_health()
    return HealthResponse(status=result.status.value, db=result.db.value)


@config_router.get("/config/public", response_model=PublicConfigResponse)
async def public_config(
    service: SystemService = Depends(get_system_service),
) -> PublicConfigResponse:
    """Return configuration that is safe for any client. Never includes keys."""
    cfg = service.public_config()
    return PublicConfigResponse(
        llm_mode=cfg.llm_mode.value,
        graph_version=cfg.graph_version,
        config_versions=dict(cfg.config_versions),
        providers={
            "groq": ProviderStatusOut(
                configured=cfg.providers.groq.configured, active=cfg.providers.groq.active
            ),
            "gemini": ProviderStatusOut(
                configured=cfg.providers.gemini.configured, active=cfg.providers.gemini.active
            ),
        },
        fallback_active=cfg.fallback_active,
    )

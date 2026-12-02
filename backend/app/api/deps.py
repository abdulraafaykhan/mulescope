"""FastAPI ``Depends`` providers.

Thin accessors over the container stored on ``app.state`` by the lifespan.
Nothing is constructed per request.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request

from backend.app.core.container import Container
from backend.app.domain.judge_readings import ReadingMarks
from backend.app.services.judge_report import JudgeReportService
from backend.app.services.system_service import SystemService


def get_container(request: Request) -> Container:
    """Return the application container."""
    container: Container = request.app.state.container
    return container


def get_system_service(request: Request) -> SystemService:
    """Return the system service."""
    service = get_container(request).system_service
    if service is None:
        raise RuntimeError("system service not initialised")
    return service


def get_app(request: Request) -> Any:
    """Return the wired application objects (services, runner, repositories)."""
    return get_container(request).extras["app"]


def get_judge_report(request: Request) -> JudgeReportService:
    """Build the Judge page service. It only reads files, so nothing is kept between requests."""
    container = get_container(request)
    judge = get_app(request).evals_config.judge
    marks = ReadingMarks(
        tie_rate=judge.compare.tie_rate,
        speed_ratio_notable=judge.compare.speed_ratio_notable,
        catch_rate_min=judge.targets.catch_rate_min,
        false_alarm_max=judge.targets.false_alarm_max,
    )
    return JudgeReportService(container.settings.eval_fixtures_dir, list(judge.providers), marks)

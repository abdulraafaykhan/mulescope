"""The Judge page of the Evaluation UI: saved results of the optional AI judges.

Read-only. It serves the files ``judge-calibrate`` and ``judge-run`` saved, so the API never
calls a judge and never holds a judge key.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from backend.app.api.deps import get_judge_report
from backend.app.services.judge_report import JudgeReportService

router = APIRouter(prefix="/evals/judge", tags=["evals"])


@router.get("")
async def judge_calibration(service: JudgeReportService = Depends(get_judge_report)) -> dict[str, Any]:
    """How each judge did on clean and deliberately damaged sentences, and the comparison."""
    return await service.calibration()


@router.get("/sentences")
async def judge_sentences(service: JudgeReportService = Depends(get_judge_report)) -> dict[str, Any]:
    """Every calibration sentence with its evidence and both judges' scores."""
    return await service.sentences()


@router.get("/runs/{run_id}")
async def judge_run(run_id: str, service: JudgeReportService = Depends(get_judge_report)) -> dict[str, Any]:
    """How the judges did on the real sentences of one eval run."""
    return await service.run(run_id)

"""Builds the Judge page: how the AI judges did on the calibration set and on a real run.

Reads the result files ``judge-calibrate`` and ``judge-run`` saved (``evals/fixtures``). It
never calls a judge and holds no key, so the page costs nothing to open. A judge with no file
is simply left out. Two judges are only compared when they were marked on exactly the same
sentences (the same fingerprint), because anything else would not be a fair comparison.
Called by ``api/routers/judge.py``.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, Final

from backend.app.core.errors import NotFound
from backend.app.domain import judge_compare as cal
from backend.app.domain import judge_run_compare as real
from backend.app.domain.judge_questions import describe_questions
from backend.app.domain.judge_readings import ReadingMarks, calibration_readings, run_readings

CALIBRATION_FILE: Final = "judge_calibration_{provider}.json"
RUN_FILE: Final = "judged_runs/{run}_{provider}.json"
RUN_ID_PATTERN: Final = re.compile(r"^[A-Za-z0-9_-]+$")
ONLY_CALIBRATED: Final = (
    "A comparison needs exactly two judges that have been calibrated. "
    "Run uv run judge-calibrate for each judge in config/evals.yaml."
)
NOT_SAME_SET: Final = (
    "The two judges were not marked on the same sentences, so they are shown side by side "
    "but not compared. Run both calibrations again on the same eval run."
)
NOT_JUDGED: Final = "This run has not been judged by two judges. Run uv run judge-run for it."
NOT_SAME_RUN: Final = "The two judges were not run on the same sentences, so they are not compared."


class JudgeReportService:
    """Loads the saved judge results and turns them into the Judge page's data."""

    def __init__(self, files_dir: Path, providers: list[str], marks: ReadingMarks) -> None:
        """Create the service.

        Args:
            files_dir: Directory holding ``judge_calibration_*.json`` and ``judged_runs/``.
            providers: Judge names in the order the page shows them (from the config).
            marks: Wording marks and the two trust marks.
        """
        self._dir = files_dir
        self._providers = providers
        self._marks = marks

    async def calibration(self) -> dict[str, Any]:
        """The calibration results of every judge that has a file, and their comparison.

        Returns:
            ``targets`` (the trust marks), ``questions`` (what every judge was asked),
            ``providers`` (numbers of each judge), ``comparison`` (``None`` unless exactly two judges share the same sentences) and
            ``note`` (why there is no comparison, or ``None``).
        """
        files = await self._read_all(CALIBRATION_FILE)
        marks = {"catch_rate_min": self._marks.catch_rate_min, "false_alarm_max": self._marks.false_alarm_max}
        summaries = [cal.summarise(f, marks) for f in files]
        result: dict[str, Any] = {
            "targets": marks,
            "questions": describe_questions(),
            "providers": summaries,
            "comparison": None,
            "note": None,
        }
        match files:
            case [first, second] if first["fingerprint"] == second["fingerprint"]:
                names = (first["provider"], second["provider"])
                result["comparison"] = {
                    "names": list(names),
                    "head_to_head": cal.head_to_head(first["items"], second["items"]),
                    "readings": calibration_readings(summaries[0], summaries[1], self._marks),
                    "examples": cal.examples(first["items"], second["items"], names),
                    **cal.differences(first["items"], second["items"], names),
                }
            case [_, _]:
                result["note"] = NOT_SAME_SET
            case _:
                result["note"] = ONLY_CALIBRATED
        return result

    async def sentences(self) -> dict[str, Any]:
        """Every calibration sentence with the evidence and both judges' scores.

        Kept apart from ``calibration`` because it is the biggest payload and only read on
        request.

        Returns:
            ``names`` (the two judges) and ``rows`` (empty with a ``note`` unless exactly two
            judges were marked on the same sentences).
        """
        files = await self._read_all(CALIBRATION_FILE)
        match files:
            case [first, second] if first["fingerprint"] == second["fingerprint"]:
                names = (first["provider"], second["provider"])
                rows = cal.all_entries(first["items"], second["items"], names)
                return {"names": list(names), "rows": rows, "note": None}
            case [_, _]:
                return {"names": [], "rows": [], "note": NOT_SAME_SET}
            case _:
                return {"names": [], "rows": [], "note": ONLY_CALIBRATED}

    async def run(self, run_id: str) -> dict[str, Any]:
        """The judges' results on the real sentences of one eval run.

        Args:
            run_id: The eval run, for example ``EVAL-0010``.

        Returns:
            ``providers`` (empty when the run was never judged), and ``comparison`` with the
            overlap of their flags, readings, the sentences they split on and the sentences
            both flagged (``None`` unless two judges ran on the same sentences).

        Raises:
            NotFound: If ``run_id`` is not a plain run id.
        """
        if not RUN_ID_PATTERN.match(run_id):
            raise NotFound(f"eval run {run_id} not found")
        files = await self._read_all(RUN_FILE, run=run_id)
        summaries = [real.summarise_run(f) for f in files]
        result: dict[str, Any] = {"run": run_id, "providers": summaries, "comparison": None, "note": None}
        match files:
            case [first, second] if first["fingerprint"] == second["fingerprint"]:
                names = (first["provider"], second["provider"])
                shared = real.overlap(first["items"], second["items"], first["sentences"])
                result["comparison"] = {
                    "names": list(names),
                    "overlap": shared,
                    "readings": run_readings(summaries[0], summaries[1], shared, self._marks),
                    **real.differences(first["items"], second["items"], names),
                }
            case [_, _]:
                result["note"] = NOT_SAME_RUN
            case _:
                result["note"] = NOT_JUDGED
        return result

    async def _read_all(self, template: str, **fields: str) -> list[dict[str, Any]]:
        """Read the file of every configured judge that has one, in the configured order."""
        found = [await self._read(template.format(provider=p, **fields)) for p in self._providers]
        return [f for f in found if f is not None]

    async def _read(self, relative: str) -> dict[str, Any] | None:
        """Read one saved file without blocking the event loop; ``None`` when it is absent."""
        path = self._dir / relative
        if not path.is_file():
            return None
        text = await asyncio.to_thread(path.read_text, encoding="utf-8")
        data: dict[str, Any] = json.loads(text)
        return data

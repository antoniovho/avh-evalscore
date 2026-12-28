from typing import Protocol
from uuid import UUID

from evalscore.domain.model.reliability.calibration import EvaluationCalibration


class GetEvaluationCalibrationPort(Protocol):
    """Calibrate the current scorecard from compatible annotated runs."""

    async def execute(self, evaluation_id: UUID) -> EvaluationCalibration: ...

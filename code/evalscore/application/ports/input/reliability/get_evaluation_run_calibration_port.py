from typing import Protocol
from uuid import UUID

from evalscore.domain.model.reliability.calibration import RunCalibration


class GetEvaluationRunCalibrationPort(Protocol):
    """GetEvaluationRunCalibration application boundary."""

    async def execute(self, run_id: UUID) -> RunCalibration: ...

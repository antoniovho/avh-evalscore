from uuid import UUID

from evalscore.application.ports.input.reliability.get_evaluation_run_calibration_port import (
    GetEvaluationRunCalibrationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_completed, require_run
from evalscore.domain.model.reliability.calibration import RunCalibration, build_calibration


class GetEvaluationRunCalibrationUseCase(GetEvaluationRunCalibrationPort):
    """GetEvaluationRunCalibration against immutable run evidence."""

    def __init__(
        self,
        evaluation_run_repository: EvaluationRunRepositoryPort,
        annotation_repository: AnnotationRepositoryPort,
    ) -> None:
        self._runs = evaluation_run_repository
        self._annotations = annotation_repository

    async def execute(self, run_id: UUID) -> RunCalibration:
        run = await require_run(self._runs, run_id)
        require_completed(run)
        return build_calibration(
            run_id,
            run.snapshot.scorecard,
            await self._runs.list_results(run_id),
            await self._annotations.list_for_run(run_id),
        )

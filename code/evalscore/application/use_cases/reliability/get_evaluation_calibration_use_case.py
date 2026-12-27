from uuid import UUID

from evalscore.application.ports.input.reliability.get_evaluation_calibration_port import (
    GetEvaluationCalibrationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_evaluation, require_run
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.reliability.calibration import EvaluationCalibration, build_calibration


class GetEvaluationCalibrationUseCase(GetEvaluationCalibrationPort):
    """Never combine annotations measured against different scorecards."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: EvaluationRunRepositoryPort,
        annotation_repository: AnnotationRepositoryPort,
    ) -> None:
        self._evaluations = evaluation_repository
        self._runs = evaluation_run_repository
        self._annotations = annotation_repository

    async def execute(self, evaluation_id: UUID) -> EvaluationCalibration:
        evaluation = await require_evaluation(self._evaluations, evaluation_id)
        results = []
        annotations = []
        included = []
        excluded = []
        for run_id in await self._annotations.list_annotated_run_ids(evaluation_id):
            run = await require_run(self._runs, run_id)
            if (
                run.status is not EvaluationRunStatus.COMPLETED
                or run.snapshot.scorecard != evaluation.scorecard
            ):
                excluded.append(run_id)
                continue
            included.append(run_id)
            results.extend(await self._runs.list_results(run_id))
            annotations.extend(await self._annotations.list_for_run(run_id))
        report = build_calibration(evaluation_id, evaluation.scorecard, results, annotations)
        return EvaluationCalibration(
            evaluation_id, tuple(included), tuple(excluded), report.metrics
        )

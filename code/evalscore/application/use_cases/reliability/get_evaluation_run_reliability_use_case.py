from uuid import UUID

from evalscore.application.ports.input.reliability.get_evaluation_run_reliability_port import (
    GetEvaluationRunReliabilityPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_completed, require_run
from evalscore.domain.model.reliability.reliability import RunReliability, build_reliability


class GetEvaluationRunReliabilityUseCase(GetEvaluationRunReliabilityPort):
    """GetEvaluationRunReliability against immutable run evidence."""

    def __init__(self, evaluation_run_repository: EvaluationRunRepositoryPort) -> None:
        self._runs = evaluation_run_repository

    async def execute(self, run_id: UUID, k: int = 1) -> RunReliability:
        require_completed(await require_run(self._runs, run_id))
        return build_reliability(run_id, await self._runs.list_results(run_id), k)

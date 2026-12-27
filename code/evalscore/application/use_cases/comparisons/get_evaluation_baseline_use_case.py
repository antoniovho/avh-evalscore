from uuid import UUID

from evalscore.application.ports.input.comparisons.get_evaluation_baseline_port import (
    GetEvaluationBaselinePort,
)
from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_evaluation
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationBaselineUseCase(GetEvaluationBaselinePort):
    """Return the baseline run of an evaluation."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        baseline_repository: EvaluationBaselineRepositoryPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._baseline_repository = baseline_repository

    async def execute(self, evaluation_id: UUID) -> EvaluationBaseline:
        """Return the baseline, or raise when the evaluation or its baseline is missing."""
        await require_evaluation(self._evaluation_repository, evaluation_id)
        baseline = await self._baseline_repository.find(evaluation_id)
        if baseline is None:
            raise EntityNotFoundError("evaluation baseline", str(evaluation_id))
        return baseline

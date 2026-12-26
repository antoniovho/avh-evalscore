from uuid import UUID

from evalscore.application.ports.input.comparisons.delete_evaluation_baseline_port import (
    DeleteEvaluationBaselinePort,
)
from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_evaluation
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class DeleteEvaluationBaselineUseCase(DeleteEvaluationBaselinePort):
    """Clear the baseline of an evaluation."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        baseline_repository: EvaluationBaselineRepositoryPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._baseline_repository = baseline_repository

    async def execute(self, evaluation_id: UUID) -> None:
        """Remove the baseline, or raise when the evaluation or its baseline is missing."""
        await require_evaluation(self._evaluation_repository, evaluation_id)
        if not await self._baseline_repository.delete(evaluation_id):
            raise EntityNotFoundError("evaluation baseline", str(evaluation_id))

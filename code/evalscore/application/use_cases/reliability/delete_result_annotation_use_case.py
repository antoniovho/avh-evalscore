from uuid import UUID

from evalscore.application.ports.input.reliability.delete_result_annotation_port import (
    DeleteResultAnnotationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.application.use_cases.reliability.lookups import require_metric
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class DeleteResultAnnotationUseCase(DeleteResultAnnotationPort):
    """DeleteResultAnnotation against immutable run evidence."""

    def __init__(
        self,
        evaluation_run_repository: EvaluationRunRepositoryPort,
        annotation_repository: AnnotationRepositoryPort,
    ) -> None:
        self._runs = evaluation_run_repository
        self._annotations = annotation_repository

    async def execute(self, run_id: UUID, result_id: UUID, metric_id: str) -> None:
        await require_metric(self._runs, run_id, result_id, metric_id)
        if not await self._annotations.delete(result_id, metric_id):
            raise EntityNotFoundError("annotation", f"{result_id}:{metric_id}")

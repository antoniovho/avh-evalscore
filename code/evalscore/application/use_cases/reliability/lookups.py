from uuid import UUID

from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_completed, require_run
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


async def require_metric(
    repository: EvaluationRunRepositoryPort, run_id: UUID, result_id: UUID, metric_id: str
) -> None:
    """Validate completion, result ownership and snapshotted metric membership."""
    require_completed(await require_run(repository, run_id))
    result = await repository.find_result(run_id, result_id)
    if result is None:
        raise EntityNotFoundError("evaluation result", str(result_id))
    if not any(metric.metric_id == metric_id for metric in result.metric_scores):
        raise EntityNotFoundError("result metric", metric_id)

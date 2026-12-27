"""Lookups shared by the comparison use cases."""

from uuid import UUID

from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunStatus,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_run_not_completed_error import (
    EvaluationRunNotCompletedError,
)


async def require_evaluation(
    repository: EvaluationRepositoryPort, evaluation_id: UUID
) -> Evaluation:
    """Return the evaluation or raise when it does not exist."""
    evaluation = await repository.find_by_id(evaluation_id)
    if evaluation is None:
        raise EntityNotFoundError("evaluation", str(evaluation_id))
    return evaluation


async def require_run(
    repository: run_repository_port.EvaluationRunRepositoryPort, run_id: UUID
) -> EvaluationRun:
    """Return the run or raise when it does not exist."""
    run = await repository.find_by_id(run_id)
    if run is None:
        raise EntityNotFoundError("evaluation run", str(run_id))
    return run


def require_completed(run: EvaluationRun) -> None:
    """Raise unless the run is COMPLETED."""
    if run.status is not EvaluationRunStatus.COMPLETED:
        raise EvaluationRunNotCompletedError(str(run.identifier), run.status.value)

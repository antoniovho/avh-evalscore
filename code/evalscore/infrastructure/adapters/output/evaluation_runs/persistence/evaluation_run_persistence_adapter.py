"""Application persistence adapter for durable Evaluation Runs."""

from datetime import datetime
from uuid import UUID

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationRunPage,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.mappers.evaluation_run_persistence_mapper import (  # noqa: E501
    result_from_record,
    result_to_record,
    run_from_record,
    run_to_record,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.repositories.evaluation_run_repository import (  # noqa: E501
    EvaluationRunRepository,
)


class EvaluationRunPersistenceAdapter:
    """Adapt the Evaluation Run persistence port to its PostgreSQL repository."""

    def __init__(self, repository: EvaluationRunRepository, trace_settings: TraceSettings) -> None:
        self._repository = repository
        self._max_field_chars = trace_settings.max_field_chars

    async def save(self, evaluation_run: EvaluationRun) -> EvaluationRun:
        record = await self._repository.save(run_to_record(evaluation_run))
        return run_from_record(record)

    async def claim_next_created(self, started_at: datetime) -> EvaluationRun | None:
        record = await self._repository.claim_next_created(started_at)
        return run_from_record(record) if record is not None else None

    async def transition(
        self,
        evaluation_run: EvaluationRun,
        expected_statuses: tuple[EvaluationRunStatus, ...],
    ) -> EvaluationRun | None:
        record = await self._repository.transition(
            run_to_record(evaluation_run), tuple(status.value for status in expected_statuses)
        )
        return run_from_record(record) if record is not None else None

    async def find_by_id(self, identifier: UUID) -> EvaluationRun | None:
        record = await self._repository.find_by_id(identifier)
        return run_from_record(record) if record is not None else None

    async def find_page(
        self, query: ListEvaluationRunsQuery | ListEvaluationCaseRunsQuery
    ) -> EvaluationRunPage:
        records, total = await self._repository.find_page(query)
        runs = tuple(run_from_record(record) for record in records)
        counts = await self._repository.count_results_by_status([run.identifier for run in runs])
        for run in runs:
            run.summary = _summary(counts.get(run.identifier, {}))
        return EvaluationRunPage(
            data=runs,
            offset=query.offset,
            limit=query.limit,
            total=total,
        )

    async def find_results_page(self, query: ListEvaluationRunResultsQuery) -> EvaluationResultPage:
        records, total = await self._repository.find_results_page(query)
        return EvaluationResultPage(
            data=tuple(result_from_record(record) for record in records),
            offset=query.offset,
            limit=query.limit,
            total=total,
        )

    async def save_result(self, result: EvaluationResult) -> EvaluationResult:
        bounded = result.bounded(self._max_field_chars)
        record = await self._repository.save_result(result_to_record(bounded))
        return result_from_record(record)

    async def find_result(self, run_id: UUID, result_id: UUID) -> EvaluationResult | None:
        record = await self._repository.find_result(run_id, result_id)
        return result_from_record(record) if record is not None else None

    async def list_results(self, run_id: UUID) -> list[EvaluationResult]:
        records = await self._repository.list_results(run_id)
        return [result_from_record(record) for record in records]


def _summary(counts: dict[str, int]) -> EvaluationRunSummary:
    return EvaluationRunSummary(
        passed=counts.get(EvaluationResultStatus.PASSED.value, 0),
        failed=counts.get(EvaluationResultStatus.FAILED.value, 0),
        errored=counts.get(EvaluationResultStatus.ERROR.value, 0),
    )

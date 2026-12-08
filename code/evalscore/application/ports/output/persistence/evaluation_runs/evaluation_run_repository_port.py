from datetime import datetime
from typing import Protocol
from uuid import UUID

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationRunPage,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunStatus,
)


class EvaluationRunRepositoryPort(Protocol):
    """Persistence contract for durable evaluation work and results."""

    async def save(self, evaluation_run: EvaluationRun) -> EvaluationRun:
        """Persist a run."""
        ...

    async def claim_next_created(self, started_at: datetime) -> EvaluationRun | None:
        """Atomically claim the next created run for processing."""
        ...

    async def transition(
        self,
        evaluation_run: EvaluationRun,
        expected_statuses: tuple[EvaluationRunStatus, ...],
    ) -> EvaluationRun | None:
        """Persist a lifecycle transition only while its current state is expected."""
        ...

    async def find_by_id(self, identifier: UUID) -> EvaluationRun | None:
        """Find one durable run by its identifier."""
        ...

    async def find_page(
        self, query: ListEvaluationRunsQuery | ListEvaluationCaseRunsQuery
    ) -> EvaluationRunPage:
        """Find a filtered page of suite or snapshotted-case runs, with result summaries."""
        ...

    async def find_results_page(self, query: ListEvaluationRunResultsQuery) -> EvaluationResultPage:
        """Find a filtered, ordered page of run results and its matching total."""
        ...

    async def save_result(self, result: EvaluationResult) -> EvaluationResult:
        """Persist one immutable evaluation result within the storage safety limits."""
        ...

    async def find_result(self, run_id: UUID, result_id: UUID) -> EvaluationResult | None:
        """Find one complete persisted result of a run."""
        ...

    async def list_results(self, run_id: UUID) -> list[EvaluationResult]:
        """List immutable results for one evaluation run."""
        ...

from typing import Protocol
from uuid import UUID

from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    EvaluationPage,
    ListEvaluationCasesQuery,
    ListEvaluationsQuery,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)


class EvaluationRepositoryPort(Protocol):
    """Persistence contract for evaluation aggregate roots and cases."""

    async def save(self, evaluation: Evaluation) -> Evaluation:
        """Persist an evaluation."""
        ...

    async def find_by_id(self, identifier: UUID) -> Evaluation | None:
        """Find an evaluation by identifier."""
        ...

    async def find_page(self, query: ListEvaluationsQuery) -> EvaluationPage:
        """Find a filtered, ordered page of evaluations and its matching total."""
        ...

    async def find_cases_page(self, query: ListEvaluationCasesQuery) -> EvaluationCasePage:
        """Find a filtered, ordered page of owned cases and its matching total."""
        ...

    async def save_case(self, evaluation_case: EvaluationCase) -> EvaluationCase:
        """Persist an evaluation case."""
        ...

    async def save_cases(self, evaluation_cases: list[EvaluationCase]) -> list[EvaluationCase]:
        """Persist several new evaluation cases in one transaction."""
        ...

    async def list_cases(self, evaluation_id: UUID) -> list[EvaluationCase]:
        """List cases owned by an evaluation."""
        ...

    async def find_case_by_id(self, evaluation_id: UUID, case_id: UUID) -> EvaluationCase | None:
        """Find a case only when it belongs to the requested evaluation."""
        ...

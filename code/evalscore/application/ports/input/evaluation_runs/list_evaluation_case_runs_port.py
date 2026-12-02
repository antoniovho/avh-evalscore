from typing import Protocol

from evalscore.application.queries.evaluation_runs import (
    EvaluationRunPage,
    ListEvaluationCaseRunsQuery,
)


class ListEvaluationCaseRunsPort(Protocol):
    """Inbound port for listing runs scheduled for one evaluation case."""

    async def execute(self, query: ListEvaluationCaseRunsQuery) -> EvaluationRunPage:
        """Return a page of runs whose snapshot includes the requested case."""
        ...

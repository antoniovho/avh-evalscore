from typing import Protocol

from evalscore.application.queries.evaluation_runs import (
    EvaluationRunPage,
    ListEvaluationRunsQuery,
)


class ListEvaluationRunsPort(Protocol):
    """Inbound port for listing runs scheduled for an evaluation suite."""

    async def execute(self, query: ListEvaluationRunsQuery) -> EvaluationRunPage:
        """Return a page of runs belonging to an evaluation."""
        ...

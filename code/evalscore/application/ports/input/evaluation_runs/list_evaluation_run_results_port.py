from typing import Protocol

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    ListEvaluationRunResultsQuery,
)


class ListEvaluationRunResultsPort(Protocol):
    """Inbound port for listing immutable results produced by one run."""

    async def execute(self, query: ListEvaluationRunResultsQuery) -> EvaluationResultPage:
        """Return a page of immutable run results."""
        ...

from typing import Protocol

from evalscore.application.queries.evaluations import (
    EvaluationCasePage,
    ListEvaluationCasesQuery,
)


class ListEvaluationCasesPort(Protocol):
    """Inbound port for listing cases of an evaluation."""

    async def execute(self, query: ListEvaluationCasesQuery) -> EvaluationCasePage:
        """Return a page of owned cases."""
        ...

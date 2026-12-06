from typing import Protocol

from evalscore.application.queries.evaluations import (
    EvaluationPage,
    ListEvaluationsQuery,
)


class ListEvaluationsPort(Protocol):
    """Inbound port for listing evaluation definitions."""

    async def execute(self, query: ListEvaluationsQuery) -> EvaluationPage:
        """Return a page of evaluations."""
        ...

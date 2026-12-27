from typing import Protocol

from evalscore.application.queries.comparisons import CompareEvaluationRunQuery
from evalscore.domain.model.comparisons.run_comparison import RunComparison


class CompareEvaluationRunPort(Protocol):
    """Compare a COMPLETED run with a baseline run of the same evaluation."""

    async def execute(self, query: CompareEvaluationRunQuery) -> RunComparison:
        """Compare a COMPLETED run with a baseline run of the same evaluation."""
        ...

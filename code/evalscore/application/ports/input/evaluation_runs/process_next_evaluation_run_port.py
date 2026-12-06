from typing import Protocol

from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
)


class ProcessNextEvaluationRunPort(Protocol):
    """Inbound port for processing one pending evaluation run."""

    async def execute(self, _: None = None) -> EvaluationRun | None:
        """Claim and process one pending evaluation run when available."""
        ...

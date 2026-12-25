import asyncio
from typing import Protocol
from uuid import UUID

from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult


class EvaluationEnginePort(Protocol):
    """Scores a target invocation (output and trace) against one evaluation case."""

    async def evaluate(
        self,
        run_id: UUID,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        invocation: TargetInvocationResult,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult:
        """Return a provider-neutral evaluation result unless cancellation is requested."""
        ...

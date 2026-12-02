from typing import Protocol

from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult


class TargetInvokerPort(Protocol):
    """Invokes a target model or external application using an evaluation case."""

    async def invoke(
        self, evaluation: Evaluation, evaluation_case: EvaluationCase
    ) -> TargetInvocationResult:
        """Return normalized target output and its optional execution trace."""
        ...

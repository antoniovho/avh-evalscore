import asyncio
from typing import Protocol

from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult


class TargetInvokerPort(Protocol):
    """Invokes a target model or external application using an evaluation case."""

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: PromptSnapshot | None = None,
    ) -> TargetInvocationResult:
        """Return output unless cancellation stops the in-flight invocation.

        ``prompt`` is the version pinned when the run was scheduled; only targets that can
        reference a prompt receive one.
        """
        ...

"""Replay pinned evidence without any provider or network operation."""

import asyncio

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult, TraceStepStatus
from evalscore.domain.model.traces.imported_trace import TraceRunInput


class TraceReplay(TargetInvokerPort):
    def __init__(self, inputs: tuple[TraceRunInput, ...]) -> None:
        self._inputs = {item.case_id: item for item in inputs}

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: PromptSnapshot | None = None,
    ) -> TargetInvocationResult:
        invocation = self._inputs[evaluation_case.identifier]
        if invocation.trace and invocation.trace.steps[-1].status is TraceStepStatus.ERROR:
            raise TargetInvocationError("imported target execution failed", invocation.trace)
        if not invocation.output.strip():
            raise TargetInvocationError("imported trace has no textual response", invocation.trace)
        return TargetInvocationResult(invocation.output, invocation.trace)

import asyncio
from datetime import UTC, datetime

from litellm import acompletion, completion_cost

from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TargetInvocationResult,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _get_litellm_profile,
    _litellm_route,
    _required_target_model,
)
from evalscore.infrastructure.adapters.output.providers.common.messages import _messages_for_case
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _response_for_trace,
    _tool_calls_from_message,
    _trace_json,
    _usage_from_response,
)


class LiteLLMTargetInvokerAdapter(TargetInvokerPort):
    """Invoke a configured model through LiteLLM."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
    ) -> TargetInvocationResult:
        """Submit the case and retain a credential-free model interaction trace."""
        _raise_if_cancelled(cancellation)
        profile = _get_litellm_profile(self._profiles, evaluation.target.profile)
        messages = _messages_for_case(evaluation_case)
        started_at = datetime.now(UTC)
        response = await acompletion(
            model=_litellm_route(_required_target_model(evaluation), profile.api_base),
            messages=messages,
            api_key=profile.api_key.get_secret_value(),
            api_base=str(profile.api_base) if profile.api_base is not None else None,
        )
        finished_at = datetime.now(UTC)
        _raise_if_cancelled(cancellation)
        message = response.choices[0].message
        content = message.content
        if not isinstance(content, str) or not content:
            raise RuntimeError("LiteLLM target returned an empty response")
        return TargetInvocationResult(
            output=content,
            trace=EvaluationTrace(
                steps=(
                    TraceStep(
                        kind=TraceStepKind.MODEL,
                        name=_required_target_model(evaluation),
                        input=_trace_json(
                            {"model": _required_target_model(evaluation), "messages": messages}
                        ),
                        output=_trace_json(_response_for_trace(response)),
                        started_at=started_at,
                        finished_at=finished_at,
                        metadata={
                            "target_kind": TargetKind.LITELLM.value,
                            "profile": evaluation.target.profile,
                        },
                        step_id="model-1",
                        usage=_usage_from_response(response),
                        cost_usd=_response_cost(response),
                        tool_calls=_tool_calls_from_message(message),
                    ),
                )
            ),
        )


def _raise_if_cancelled(cancellation: asyncio.Event) -> None:
    if cancellation.is_set():
        raise asyncio.CancelledError


def _response_cost(response: object) -> float | None:
    """Price the response with LiteLLM's model cost map, when the model is known."""
    try:
        return float(completion_cost(completion_response=response))
    except Exception:
        return None

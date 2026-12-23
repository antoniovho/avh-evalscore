"""DeepEval judge models per provider that record a sanitized, provider-neutral judge trace."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from deepeval.models import AzureOpenAIModel, LiteLLMModel, OllamaModel, OpenAIModel

from evalscore.config import (
    AzureOpenAIJudgeProfile,
    LiteLLMJudgeProfile,
    OllamaJudgeProfile,
    OpenAIJudgeProfile,
    ProviderProfilesSettings,
)
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TokenUsage,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _litellm_route,
)
from evalscore.infrastructure.adapters.output.providers.common.tracing import (
    _response_for_trace,
    _trace_json,
)


class JudgeTraceRecorder:
    """Record each DeepEval generation as a sanitized MODEL step with usage and cost.

    Provider subclasses report token usage through ``_record_usage`` from the hook
    their DeepEval model exposes; the recorder state is created before the DeepEval
    constructor runs because it may already load the provider client.
    """

    name: str

    def __init__(self, *, trace_profile: str, trace_provider: str, **kwargs: Any) -> None:
        self._trace_profile = trace_profile
        self._trace_provider = trace_provider
        self._trace_steps: list[TraceStep] = []
        self._pending_usage: TokenUsage | None = None
        super().__init__(**kwargs)

    @property
    def trace(self) -> EvaluationTrace:
        return EvaluationTrace(steps=tuple(self._trace_steps))

    def generate(self, prompt, schema=None, audio=None):
        self._pending_usage = None
        started_at = datetime.now(UTC)
        response = super().generate(prompt, schema=schema, audio=audio)  # type: ignore[misc]
        parsed_output, cost = response if isinstance(response, tuple) else (response, None)
        self._record_step(prompt, _response_for_trace(parsed_output), cost, started_at)
        return response

    def generate_raw_response(self, prompt, *args, **kwargs):
        # DeepEval scores G-Eval through this log-probability call, bypassing generate().
        # Providers without it raise AttributeError before any step is recorded, which
        # keeps DeepEval's schema fallback unchanged.
        self._pending_usage = None
        started_at = datetime.now(UTC)
        response = super().generate_raw_response(prompt, *args, **kwargs)  # type: ignore[misc]
        raw, cost = response if isinstance(response, tuple) else (response, None)
        self._record_step(prompt, _raw_message_content(raw), cost, started_at)
        return response

    def _record_step(
        self, prompt: object, output: object, cost: object, started_at: datetime
    ) -> None:
        self._trace_steps.append(
            TraceStep(
                kind=TraceStepKind.MODEL,
                name=str(self.name),
                input=_trace_json({"model": str(self.name), "prompt": prompt}),
                output=_trace_json(output),
                started_at=started_at,
                finished_at=datetime.now(UTC),
                metadata={
                    "role": "judge",
                    "profile": self._trace_profile,
                    "provider": self._trace_provider,
                },
                step_id=f"judge-{len(self._trace_steps) + 1}",
                usage=self._pending_usage,
                cost_usd=float(cost) if isinstance(cost, int | float) else None,
            )
        )
        self._pending_usage = None

    def _record_usage(
        self, prompt_tokens: int | None, completion_tokens: int | None, cached_tokens: int = 0
    ) -> None:
        prompt = prompt_tokens or 0
        completion = completion_tokens or 0
        self._pending_usage = TokenUsage(
            prompt_tokens=prompt,
            completion_tokens=completion,
            total_tokens=prompt + completion,
            cached_tokens=cached_tokens,
        )


class TracingLiteLLMJudge(JudgeTraceRecorder, LiteLLMModel):
    def calculate_cost(self, input_tokens, output_tokens, response=None):
        usage = getattr(response, "usage", None)
        details = getattr(usage, "prompt_tokens_details", None)
        self._record_usage(input_tokens, output_tokens, getattr(details, "cached_tokens", 0) or 0)
        return super().calculate_cost(input_tokens, output_tokens, response=response)


class TracingOpenAIJudge(JudgeTraceRecorder, OpenAIModel):
    def calculate_cost(self, input_tokens, output_tokens, audio_input_tokens=0):
        self._record_usage(input_tokens, output_tokens)
        return super().calculate_cost(input_tokens, output_tokens, audio_input_tokens)


class TracingAzureOpenAIJudge(JudgeTraceRecorder, AzureOpenAIModel):
    def calculate_cost(self, input_tokens, output_tokens, audio_input_tokens=0):
        self._record_usage(input_tokens, output_tokens)
        return super().calculate_cost(input_tokens, output_tokens, audio_input_tokens)


class TracingOllamaJudge(JudgeTraceRecorder, OllamaModel):
    def load_model(self, async_mode: bool = False):
        client = super().load_model(async_mode=async_mode)
        if async_mode:
            return client
        return _UsageRecordingOllamaClient(client, self._record_usage)


class _UsageRecordingOllamaClient:
    """Forward to the Ollama client and report the token counts of each chat response."""

    def __init__(self, client: Any, record: Callable[[int | None, int | None], None]) -> None:
        self._client = client
        self._record = record

    def chat(self, *args: Any, **kwargs: Any) -> Any:
        response = self._client.chat(*args, **kwargs)
        self._record(
            getattr(response, "prompt_eval_count", None), getattr(response, "eval_count", None)
        )
        return response

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


class JudgeModelResolver:
    """Build the DeepEval judge model of a judge profile according to its provider."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    def resolve(self, profile_name: str, model: str) -> JudgeTraceRecorder:
        profile = self._profiles.judge_profiles.get(profile_name)
        if profile is None:
            raise RuntimeError(f"judge profile '{profile_name}' is not configured")
        trace = {"trace_profile": profile_name, "trace_provider": profile.provider}
        if isinstance(profile, LiteLLMJudgeProfile):
            return TracingLiteLLMJudge(
                model=_litellm_route(model, profile.api_base),
                api_key=profile.api_key.get_secret_value(),
                base_url=str(profile.api_base) if profile.api_base is not None else None,
                temperature=0,
                **trace,
            )
        if isinstance(profile, OpenAIJudgeProfile):
            return TracingOpenAIJudge(
                model=model,
                api_key=profile.api_key.get_secret_value(),
                base_url=str(profile.base_url) if profile.base_url is not None else None,
                temperature=0,
                **trace,
            )
        if isinstance(profile, AzureOpenAIJudgeProfile):
            return TracingAzureOpenAIJudge(
                model=model,
                deployment_name=model,
                api_key=profile.api_key.get_secret_value(),
                base_url=str(profile.endpoint),
                api_version=profile.api_version,
                temperature=0,
                **trace,
            )
        if isinstance(profile, OllamaJudgeProfile):
            return TracingOllamaJudge(
                model=model,
                base_url=str(profile.base_url),
                temperature=0,
                generation_kwargs=(
                    {"num_predict": profile.max_tokens} if profile.max_tokens is not None else None
                ),
                **trace,
            )
        raise RuntimeError(f"judge provider '{profile.provider}' is not supported")


def _raw_message_content(raw: object) -> object:
    """Return the assistant text of a raw chat completion, or the sanitized response."""
    choices = getattr(raw, "choices", None)
    if isinstance(choices, list) and choices:
        content = getattr(getattr(choices[0], "message", None), "content", None)
        if isinstance(content, str):
            return content
    return _response_for_trace(raw)

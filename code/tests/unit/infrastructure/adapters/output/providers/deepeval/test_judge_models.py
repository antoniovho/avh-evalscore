import json
from types import SimpleNamespace

import litellm
import ollama
import pytest
from deepeval.metrics import GEval
from deepeval.models import AzureOpenAIModel, LiteLLMModel, OpenAIModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from pydantic import SecretStr
from pytest_mock import MockerFixture

from evalscore.config import (
    AzureOpenAIJudgeProfile,
    LiteLLMJudgeProfile,
    OllamaJudgeProfile,
    OpenAIJudgeProfile,
    ProviderProfilesSettings,
)
from evalscore.domain.model.traces.evaluation_trace import TokenUsage, TraceStepKind
from evalscore.infrastructure.adapters.output.providers.deepeval.judge_models import (
    JudgeModelResolver,
    TracingAzureOpenAIJudge,
    TracingLiteLLMJudge,
    TracingOllamaJudge,
    TracingOpenAIJudge,
)


class TestJudgeModelResolver:
    @pytest.mark.parametrize(
        ("max_tokens", "options"),
        [(1024, {"temperature": 0.0, "num_predict": 1024}), (None, {"temperature": 0.0})],
        ids=["bounded", "existing-default"],
    )
    def test_when_ollama_profile_has_token_limit_expect_chat_options_match(
        self, mocker: MockerFixture, max_tokens: int | None, options: dict
    ) -> None:
        chat = mocker.patch.object(
            ollama.Client,
            "chat",
            return_value=SimpleNamespace(
                message=SimpleNamespace(content="verdict"), prompt_eval_count=70, eval_count=30
            ),
        )
        profile = OllamaJudgeProfile(provider="OLLAMA", max_tokens=max_tokens)
        judge = JudgeModelResolver(_settings({"judge": profile})).resolve("judge", "llama3.1")

        output = judge.generate("prompt")

        assert output == ("verdict", 0)
        assert chat.call_args.kwargs["options"] == options
        assert judge.trace.steps[0].usage == TokenUsage(70, 30, 100, 0)

    @pytest.mark.parametrize(
        ("profile", "model", "expected_type"),
        [
            (
                LiteLLMJudgeProfile(provider="LITELLM", api_key=SecretStr("k")),
                "openai/gpt-4.1-mini",
                TracingLiteLLMJudge,
            ),
            (
                OpenAIJudgeProfile(provider="OPENAI", api_key=SecretStr("k")),
                "gpt-4.1-mini",
                TracingOpenAIJudge,
            ),
            (
                AzureOpenAIJudgeProfile(
                    provider="AZURE_OPENAI",
                    api_key=SecretStr("k"),
                    endpoint="https://judge.openai.azure.com",
                    api_version="2024-10-21",
                ),
                "judge-deployment",
                TracingAzureOpenAIJudge,
            ),
            (OllamaJudgeProfile(provider="OLLAMA"), "llama3.1", TracingOllamaJudge),
        ],
        ids=["litellm", "openai", "azure-openai", "ollama"],
    )
    def test_when_profile_is_configured_expect_judge_of_its_provider(
        self, profile, model: str, expected_type: type
    ) -> None:
        resolver = JudgeModelResolver(_settings({"judge": profile}))

        judge = resolver.resolve("judge", model)

        assert isinstance(judge, expected_type)
        assert judge.name == model
        assert judge.trace.steps == ()

    def test_when_azure_profile_is_resolved_expect_model_used_as_deployment(self) -> None:
        profile = AzureOpenAIJudgeProfile(
            provider="AZURE_OPENAI",
            api_key=SecretStr("k"),
            endpoint="https://judge.openai.azure.com",
            api_version="2024-10-21",
        )

        judge = JudgeModelResolver(_settings({"judge": profile})).resolve("judge", "my-deploy")

        assert judge.deployment_name == "my-deploy"
        assert judge.api_version == "2024-10-21"

    def test_when_litellm_profile_uses_a_gateway_expect_proxy_route(self) -> None:
        profile = LiteLLMJudgeProfile(
            provider="LITELLM", api_key=SecretStr("k"), api_base="http://litellm:4000"
        )

        judge = JudgeModelResolver(_settings({"judge": profile})).resolve("judge", "local-model")

        assert judge.name == "litellm_proxy/local-model"
        assert judge.base_url.rstrip("/") == "http://litellm:4000"

    def test_when_profile_is_missing_expect_configuration_error(self) -> None:
        resolver = JudgeModelResolver(_settings({}))

        with pytest.raises(RuntimeError, match="judge profile 'judge' is not configured"):
            resolver.resolve("judge", "gpt-4.1-mini")


class TestTracingJudges:
    def test_when_litellm_judge_generates_expect_sanitized_step_with_usage_and_cost(
        self, monkeypatch
    ) -> None:
        response = SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens_details=SimpleNamespace(cached_tokens=4))
        )

        def generate(self, prompt, schema=None, audio=None):
            return '{"score": 1}', self.calculate_cost(120, 30, response=response)

        monkeypatch.setattr(LiteLLMModel, "generate", generate)
        monkeypatch.setattr(LiteLLMModel, "calculate_cost", lambda *_a, **_k: 0.002)
        judge = TracingLiteLLMJudge(
            model="openai/gpt-4.1-mini",
            api_key="k",
            trace_profile="judge",
            trace_provider="LITELLM",
        )

        judge.generate("Judge whether the answer is correct.")

        step = judge.trace.steps[0]
        assert step.kind is TraceStepKind.MODEL
        assert step.step_id == "judge-1"
        assert step.metadata == {"role": "judge", "profile": "judge", "provider": "LITELLM"}
        assert "Judge whether" in (step.input or "")
        assert "score" in (step.output or "")
        assert step.usage == TokenUsage(120, 30, 150, 4)
        assert step.cost_usd == 0.002

    @pytest.mark.parametrize(
        ("judge_type", "base_type", "extra"),
        [
            (TracingOpenAIJudge, OpenAIModel, {}),
            (
                TracingAzureOpenAIJudge,
                AzureOpenAIModel,
                {
                    "deployment_name": "judge",
                    "base_url": "https://judge.openai.azure.com",
                    "api_version": "2024-10-21",
                },
            ),
        ],
        ids=["openai", "azure-openai"],
    )
    def test_when_openai_family_judge_generates_expect_usage_and_known_model_cost(
        self, monkeypatch, judge_type: type, base_type: type, extra: dict
    ) -> None:
        def generate(self, prompt, schema=None, audio=None):
            return "verdict", self.calculate_cost(1000, 500)

        monkeypatch.setattr(base_type, "generate", generate)
        judge = judge_type(
            model="gpt-4.1-mini",
            api_key="k",
            trace_profile="judge",
            trace_provider="OPENAI",
            **extra,
        )

        judge.generate("prompt")
        judge.generate("prompt")

        steps = judge.trace.steps
        assert [step.step_id for step in steps] == ["judge-1", "judge-2"]
        assert steps[0].usage == TokenUsage(1000, 500, 1500, 0)
        assert steps[0].cost_usd is not None and steps[0].cost_usd > 0

    def test_when_ollama_judge_generates_expect_usage_from_chat_response_and_zero_cost(
        self, monkeypatch
    ) -> None:
        monkeypatch.setattr(
            ollama.Client,
            "chat",
            lambda *_a, **_k: SimpleNamespace(
                message=SimpleNamespace(content="verdict"), prompt_eval_count=70, eval_count=30
            ),
        )
        judge = TracingOllamaJudge(
            model="llama3.1",
            base_url="http://localhost:11434",
            trace_profile="local",
            trace_provider="OLLAMA",
        )

        output = judge.generate("prompt")

        step = judge.trace.steps[0]
        assert output == ("verdict", 0)
        assert step.usage == TokenUsage(70, 30, 100, 0)
        assert step.cost_usd == 0.0
        assert step.metadata["provider"] == "OLLAMA"


class TestGEvalJudgeTrace:
    def test_when_g_eval_scores_with_log_probabilities_expect_every_judge_call_traced(
        self, monkeypatch
    ) -> None:
        responses = iter(
            [
                '{"steps": ["Check accuracy."]}',
                '{"score": 8, "reason": "Accurate."}',
            ]
        )

        def completion(**params):
            return litellm.ModelResponse(
                model="openai/gpt-4.1-mini",
                choices=[{"message": {"role": "assistant", "content": next(responses)}}],
                usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            )

        monkeypatch.setattr(litellm, "completion", completion)
        judge = TracingLiteLLMJudge(
            model="openai/gpt-4.1-mini",
            api_key="k",
            trace_profile="judge",
            trace_provider="LITELLM",
        )
        metric = GEval(
            name="Accuracy",
            criteria="The answer must be accurate.",
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT],
            model=judge,
            async_mode=False,
        )

        metric.measure(LLMTestCase(input="Where is my order?", actual_output="Dispatched."))

        steps = judge.trace.steps
        assert [step.step_id for step in steps] == ["judge-1", "judge-2"]
        assert json.loads(steps[1].output or "") == '{"score": 8, "reason": "Accurate."}'
        assert all(step.usage == TokenUsage(10, 5, 15, 0) for step in steps)
        assert judge.trace.usage_totals().model_calls == 2

    def test_when_provider_has_no_raw_responses_expect_attribute_error_without_step(
        self,
    ) -> None:
        judge = TracingOllamaJudge(
            model="llama3.1",
            base_url="http://localhost:11434",
            trace_profile="local",
            trace_provider="OLLAMA",
        )

        with pytest.raises(AttributeError):
            judge.generate_raw_response("prompt", top_logprobs=5)

        assert judge.trace.steps == ()


def _settings(judge_profiles: dict) -> ProviderProfilesSettings:
    return ProviderProfilesSettings(_env_file=None, judge_profiles=judge_profiles)

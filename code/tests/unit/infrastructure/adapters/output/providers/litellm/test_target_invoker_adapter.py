import asyncio
import json
from dataclasses import replace

from pytest_mock import MockerFixture

from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import TargetConfiguration, TargetKind
from evalscore.domain.model.traces.evaluation_trace import TraceStepKind
from evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter import (
    LiteLLMTargetInvokerAdapter,
)
from tests.mothers.evaluations import NOW, a_trajectory_case, an_evaluation


class TestLiteLLMTargetInvokerAdapter:
    async def test_when_model_is_invoked_expect_request_and_sanitized_trace(
        self, mocker: MockerFixture
    ) -> None:
        response = mocker.Mock(
            choices=[mocker.Mock(message=mocker.Mock(content="Order dispatched."))]
        )
        response.model_dump.return_value = {
            "choices": [{"message": {"content": "Order dispatched."}}],
            "authorization": "Bearer test-key",
        }
        completion = mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.acompletion",
            new_callable=mocker.AsyncMock,
            return_value=response,
        )
        clock = mocker.patch(
            "evalscore.infrastructure.adapters.output.providers.litellm.target_invoker_adapter.datetime"
        )
        clock.now.return_value = NOW
        profiles = ProviderProfilesSettings.model_validate(
            {"litellm_profiles": {"target": {"api_key": "test-key"}}}
        )
        evaluation = replace(
            an_evaluation(),
            target=TargetConfiguration(
                kind=TargetKind.LITELLM, profile="target", model="openai/gpt-4.1-mini"
            ),
        )
        evaluation_case = a_trajectory_case()
        invoker = LiteLLMTargetInvokerAdapter(profiles)

        result = await invoker.invoke(evaluation, evaluation_case, asyncio.Event())

        completion.assert_awaited_once_with(
            model="openai/gpt-4.1-mini",
            messages=[{"role": "user", "content": evaluation_case.input}],
            api_key="test-key",
            api_base=None,
        )
        assert result.output == "Order dispatched."
        assert result.trace is not None
        step = result.trace.steps[0]
        assert step.kind is TraceStepKind.MODEL
        assert step.started_at == NOW
        assert step.finished_at == NOW
        assert step.input is not None
        assert step.output is not None
        assert json.loads(step.input) == {
            "model": "openai/gpt-4.1-mini",
            "messages": [{"role": "user", "content": evaluation_case.input}],
        }
        assert json.loads(step.output) == {
            "choices": [{"message": {"content": "Order dispatched."}}],
            "authorization": "[REDACTED]",
        }

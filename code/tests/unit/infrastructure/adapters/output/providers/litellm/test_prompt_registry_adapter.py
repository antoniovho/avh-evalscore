import httpx
import pytest

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.prompts import RemotePromptDescriptor
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.output.providers.litellm import prompt_registry_adapter
from evalscore.infrastructure.adapters.output.providers.litellm.prompt_registry_adapter import (
    LiteLLMPromptRegistryAdapter,
)

PROFILES = {
    "litellm_profiles": {
        "gateway": {"api_key": "secret", "api_base": "https://gw.example/"},
        "direct": {"api_key": "k"},
    },
    "http_target_profiles": {"agent": {"endpoint": "https://agent.example/evaluate"}},
}
UNAVAILABLE = EvaluationConfigurationUnavailableError
PROMPT_INFO = {
    "prompt_spec": {
        "prompt_id": "support-agent.v2",
        "version": 2,
        "environment": "production",
        "prompt_info": {"prompt_type": "db"},
    },
    "raw_prompt_template": {"content": "System: help {{customerName}}."},
}


class TestLiteLLMPromptRegistryAdapter:
    @pytest.fixture
    def adapter(self) -> LiteLLMPromptRegistryAdapter:
        return LiteLLMPromptRegistryAdapter(ProviderProfilesSettings.model_validate(PROFILES))

    @pytest.fixture
    def gateway(self, monkeypatch):
        state: dict[str, object] = {"responses": {}, "requests": []}

        def handler(request: httpx.Request) -> httpx.Response:
            state["requests"].append(request)
            response = state["responses"].get(request.url.path)
            if isinstance(response, Exception):
                raise response
            return response or httpx.Response(404)

        real_client = httpx.AsyncClient
        monkeypatch.setattr(
            prompt_registry_adapter.httpx,
            "AsyncClient",
            lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        )
        return state

    async def test_when_gateway_lists_prompts_expect_valid_entries_sorted_and_authorised(
        self, adapter, gateway
    ) -> None:
        gateway["responses"]["/prompts/list"] = httpx.Response(
            200,
            json={
                "prompts": [
                    {"prompt_id": "triage.v3", "updated_at": "2026-05-01T10:00:00+00:00"},
                    {"prompt_id": "-invalid"},
                    "not-an-object",
                    {
                        "prompt_id": "support-agent",
                        "version": 2,
                        "environment": "production",
                        "prompt_info": {"prompt_type": "db"},
                        "updated_at": "not-a-date",
                    },
                ]
            },
        )

        prompts = await adapter.list_prompts(TargetKind.LITELLM, "gateway")

        assert prompts.status is AvailabilityStatus.AVAILABLE
        assert prompts.prompts[0] == RemotePromptDescriptor(
            identifier="support-agent", version=2, prompt_type="db", environment="production"
        )
        assert (prompts.prompts[1].identifier, prompts.prompts[1].version) == ("triage.v3", 3)
        assert prompts.prompts[1].updated_at is not None
        assert len(prompts.prompts) == 2
        request = gateway["requests"][0]
        assert str(request.url) == "https://gw.example/prompts/list"
        assert request.headers["Authorization"] == "Bearer secret"

    @pytest.mark.parametrize(
        ("response", "detail"),
        [
            (httpx.Response(503), "returned HTTP 503"),
            (httpx.Response(200, json={"prompts": "x"}), "invalid prompt list"),
            (httpx.Response(200, text="not json"), "invalid prompt list"),
            (httpx.ConnectError("down"), "did not respond"),
        ],
        ids=["http-error", "bad-shape", "not-json", "no-response"],
    )
    async def test_when_gateway_list_fails_expect_unavailable_status(
        self, adapter, gateway, response, detail
    ) -> None:
        gateway["responses"]["/prompts/list"] = response

        prompts = await adapter.list_prompts(TargetKind.LITELLM, "gateway")

        assert prompts.status is AvailabilityStatus.UNAVAILABLE
        assert detail in prompts.detail

    @pytest.mark.parametrize(
        ("kind", "profile", "expected"),
        [
            (TargetKind.LITELLM, "missing", None),
            (TargetKind.HTTP, "missing", None),
            (TargetKind.LITELLM, "direct", AvailabilityStatus.UNKNOWN),
            (TargetKind.HTTP, "agent", AvailabilityStatus.UNKNOWN),
        ],
    )
    async def test_when_profile_has_no_gateway_registry_expect_no_call(
        self, adapter, gateway, kind, profile, expected
    ) -> None:
        prompts = await adapter.list_prompts(kind, profile)

        assert (prompts.status if prompts is not None else None) is expected
        assert gateway["requests"] == []

    async def test_when_prompt_exists_expect_version_template_and_environment(
        self, adapter, gateway
    ) -> None:
        gateway["responses"]["/prompts/support-agent.v2/info"] = httpx.Response(
            200, json=PROMPT_INFO
        )

        prompt = await adapter.get_prompt(TargetKind.LITELLM, "gateway", "support-agent.v2")

        assert (prompt.identifier, prompt.version, prompt.prompt_type) == (
            "support-agent.v2",
            2,
            "db",
        )
        assert prompt.template == "System: help {{customerName}}."
        assert prompt.environments == ("production",)

    @pytest.mark.parametrize(
        ("response", "error"),
        [
            (httpx.Response(404), EntityNotFoundError),
            (httpx.Response(400), EntityNotFoundError),
            (httpx.Response(500), EvaluationConfigurationUnavailableError),
            (
                httpx.Response(200, json={"prompt_spec": "x"}),
                EvaluationConfigurationUnavailableError,
            ),
            (httpx.ReadTimeout("slow"), EvaluationConfigurationUnavailableError),
        ],
        ids=["404", "400", "500", "bad-shape", "timeout"],
    )
    async def test_when_prompt_cannot_be_read_expect_domain_error(
        self, adapter, gateway, response, error
    ) -> None:
        gateway["responses"]["/prompts/support-agent/info"] = response

        with pytest.raises(error):
            await adapter.get_prompt(TargetKind.LITELLM, "gateway", "support-agent")

    @pytest.mark.parametrize(
        ("kind", "profile", "prompt_id", "error"),
        [
            (TargetKind.LITELLM, "gateway", "../admin", ValidationError),
            (TargetKind.LITELLM, "direct", "support-agent", ValidationError),
            (TargetKind.LITELLM, "missing", "support-agent", EntityNotFoundError),
            (TargetKind.HTTP, "agent", "support-agent", ValidationError),
            (TargetKind.HTTP, "missing", "support-agent", EntityNotFoundError),
        ],
        ids=["bad-id", "no-gateway", "unknown-profile", "http-kind", "unknown-http"],
    )
    async def test_when_request_is_not_servable_expect_error_without_call(
        self, adapter, gateway, kind, profile, prompt_id, error
    ) -> None:
        with pytest.raises(error):
            await adapter.get_prompt(kind, profile, prompt_id)

        assert gateway["requests"] == []

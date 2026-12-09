import httpx
import pytest

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.catalog import (
    JudgeProfileDescriptor,
    JudgeProvider,
    ProfileModels,
    TargetProfileDescriptor,
)
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.infrastructure.adapters.output.providers.catalog import profile_catalog_adapter
from evalscore.infrastructure.adapters.output.providers.catalog.profile_catalog_adapter import (
    ProviderProfileCatalogAdapter,
)

PROFILES = {
    "judge_profiles": {
        "gateway": {"provider": "LITELLM", "api_key": "k", "api_base": "https://gw.example"},
        "direct": {"provider": "LITELLM", "api_key": "k"},
        "openai": {"provider": "OPENAI", "api_key": "sk"},
        "azure": {
            "provider": "AZURE_OPENAI",
            "api_key": "k",
            "endpoint": "https://judge.openai.azure.com",
            "api_version": "2024-10-21",
            "deployments": ["gpt-4.1-mini"],
        },
        "azure-unlisted": {
            "provider": "AZURE_OPENAI",
            "api_key": "k",
            "endpoint": "https://judge.openai.azure.com",
            "api_version": "2024-10-21",
        },
        "local": {"provider": "OLLAMA", "base_url": "http://ollama:11434"},
    },
    "litellm_profiles": {"gateway": {"api_key": "k", "api_base": "https://gw.example"}},
    "http_target_profiles": {"agent": {"endpoint": "https://agent.example/evaluate"}},
    "aillm_runtime_profiles": {"runtime": {"api_key": "vk", "api_base": "https://rt.example"}},
}


class TestProviderProfileCatalogAdapter:
    @pytest.fixture
    def adapter(self) -> ProviderProfileCatalogAdapter:
        return ProviderProfileCatalogAdapter(ProviderProfilesSettings.model_validate(PROFILES))

    @pytest.fixture
    def requests(self, monkeypatch) -> list[httpx.Request]:
        seen: list[httpx.Request] = []
        responses = {
            "https://gw.example/v1/models": httpx.Response(
                200, json={"data": [{"id": "b"}, {"id": "a"}, {"id": "a"}, {"x": 1}]}
            ),
            "https://api.openai.com/v1/models": httpx.Response(401),
            "http://ollama:11434/api/tags": httpx.Response(
                200, json={"models": [{"name": "llama3.1:latest"}]}
            ),
            "https://rt.example/v1/models": httpx.Response(200, text="not json"),
        }

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return responses[str(request.url)]

        real_client = httpx.AsyncClient
        monkeypatch.setattr(
            profile_catalog_adapter.httpx,
            "AsyncClient",
            lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        )
        return seen

    def test_when_profiles_are_listed_expect_names_and_providers_without_secrets(
        self, adapter
    ) -> None:
        judges = adapter.judge_profiles()

        assert judges[0] == JudgeProfileDescriptor("azure", JudgeProvider.AZURE_OPENAI)
        assert [judge.name for judge in judges] == sorted(PROFILES["judge_profiles"])

    @pytest.mark.parametrize(
        ("kind", "expected"),
        [
            (
                None,
                (
                    TargetProfileDescriptor("gateway", TargetKind.LITELLM),
                    TargetProfileDescriptor("agent", TargetKind.HTTP),
                    TargetProfileDescriptor("runtime", TargetKind.AILLM_RUNTIME),
                ),
            ),
            (TargetKind.HTTP, (TargetProfileDescriptor("agent", TargetKind.HTTP),)),
        ],
        ids=["all-kinds", "http-only"],
    )
    def test_when_target_profiles_are_listed_expect_optional_kind_filter(
        self, adapter, kind, expected
    ) -> None:
        profiles = adapter.target_profiles(kind)

        assert profiles == expected
        assert [profile.model_selection for profile in profiles] == [
            profile.kind is not TargetKind.HTTP for profile in expected
        ]

    async def test_when_gateway_answers_expect_sorted_unique_models_and_bearer_key(
        self, adapter, requests
    ) -> None:
        models = await adapter.judge_models("gateway")

        assert models == ProfileModels("gateway", AvailabilityStatus.AVAILABLE, ("a", "b"))
        assert requests[0].headers["authorization"] == "Bearer k"

    @pytest.mark.parametrize(
        ("profile", "expected"),
        [
            (
                "openai",
                ProfileModels(
                    "openai", AvailabilityStatus.UNAVAILABLE, (), "the OpenAI API returned HTTP 401"
                ),
            ),
            ("local", ProfileModels("local", AvailabilityStatus.AVAILABLE, ("llama3.1:latest",))),
            ("azure", ProfileModels("azure", AvailabilityStatus.AVAILABLE, ("gpt-4.1-mini",))),
            (
                "azure-unlisted",
                ProfileModels(
                    "azure-unlisted",
                    AvailabilityStatus.UNKNOWN,
                    (),
                    "the profile does not list its Azure OpenAI deployments",
                ),
            ),
            (
                "direct",
                ProfileModels(
                    "direct",
                    AvailabilityStatus.UNKNOWN,
                    (),
                    "the profile does not define a LiteLLM Gateway URL",
                ),
            ),
        ],
        ids=["openai-rejected", "ollama", "azure-deployments", "azure-unlisted", "litellm-direct"],
    )
    async def test_when_judge_models_are_read_expect_provider_specific_catalogue(
        self, adapter, requests, profile: str, expected: ProfileModels
    ) -> None:
        models = await adapter.judge_models(profile)

        assert models == expected

    @pytest.mark.parametrize(
        ("kind", "profile", "status"),
        [
            (TargetKind.LITELLM, "gateway", AvailabilityStatus.AVAILABLE),
            (TargetKind.AILLM_RUNTIME, "runtime", AvailabilityStatus.UNAVAILABLE),
            (TargetKind.HTTP, "agent", AvailabilityStatus.UNKNOWN),
        ],
        ids=["litellm", "aillm-invalid-json", "http"],
    )
    async def test_when_target_models_are_read_expect_status_per_kind(
        self, adapter, requests, kind, profile: str, status: AvailabilityStatus
    ) -> None:
        models = await adapter.target_models(kind, profile)

        assert models is not None and models.status is status

    @pytest.mark.parametrize(
        ("kind", "profile"),
        [
            (TargetKind.LITELLM, "missing"),
            (TargetKind.AILLM_RUNTIME, "gateway"),
            (TargetKind.HTTP, "runtime"),
        ],
        ids=["unknown-litellm", "litellm-name-as-runtime", "runtime-name-as-http"],
    )
    async def test_when_target_profile_is_not_configured_for_kind_expect_none(
        self, adapter, kind, profile: str
    ) -> None:
        models = await adapter.target_models(kind, profile)

        assert models is None

    async def test_when_judge_profile_is_missing_expect_none(self, adapter) -> None:
        models = await adapter.judge_models("missing")

        assert models is None

    async def test_when_provider_does_not_respond_expect_unavailable(
        self, adapter, monkeypatch
    ) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("refused", request=request)

        real_client = httpx.AsyncClient
        monkeypatch.setattr(
            profile_catalog_adapter.httpx,
            "AsyncClient",
            lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
        )

        models = await adapter.judge_models("local")

        assert models == ProfileModels(
            "local", AvailabilityStatus.UNAVAILABLE, (), "Ollama did not respond"
        )

from datetime import UTC, datetime
from uuid import uuid4

import httpx
from pydantic import SecretStr

from evalscore.application.services.availability import AvailabilityStatus
from evalscore.config import AillmRuntimeProfile, LiteLLMProfile, ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    DeepEvalMetricKind,
    Evaluation,
    EvaluatorConfiguration,
    TargetConfiguration,
    TargetKind,
)
from evalscore.infrastructure.adapters.output.providers.litellm.availability_adapter import (
    LiteLLMAvailabilityAdapter,
)


class StubAsyncClient:
    requests: list[tuple[str, dict[str, str]]] = []
    response = httpx.Response(200, json={"data": []})

    def __init__(self, **_: object) -> None:
        pass

    async def __aenter__(self) -> "StubAsyncClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def get(self, url: str, *, headers: dict[str, str]) -> httpx.Response:
        self.requests.append((url, headers))
        return self.response


class TestLiteLLMAvailabilityAdapter:
    async def test_when_catalogue_contains_judge_expect_available(self, monkeypatch) -> None:
        monkeypatch.setattr(StubAsyncClient, "requests", [])
        monkeypatch.setattr(
            StubAsyncClient,
            "response",
            httpx.Response(200, json={"data": [{"id": "openai/gpt-4.1-mini"}]}),
        )
        monkeypatch.setattr(
            "evalscore.infrastructure.adapters.output.providers.litellm.availability_adapter.httpx.AsyncClient",
            StubAsyncClient,
        )
        adapter = LiteLLMAvailabilityAdapter(_profiles(api_base="https://gateway.example"))

        availability = await adapter.check(_evaluation(target_kind=TargetKind.HTTP))

        assert availability.checks[0].status is AvailabilityStatus.AVAILABLE
        assert StubAsyncClient.requests == [
            (
                "https://gateway.example/v1/models",
                {"Authorization": "Bearer gateway-key"},
            )
        ]

    async def test_when_catalogue_omits_model_expect_unavailable(self, monkeypatch) -> None:
        monkeypatch.setattr(StubAsyncClient, "requests", [])
        monkeypatch.setattr(
            StubAsyncClient,
            "response",
            httpx.Response(200, json={"data": [{"id": "openai/gpt-4o"}]}),
        )
        monkeypatch.setattr(
            "evalscore.infrastructure.adapters.output.providers.litellm.availability_adapter.httpx.AsyncClient",
            StubAsyncClient,
        )
        adapter = LiteLLMAvailabilityAdapter(_profiles(api_base="https://gateway.example"))

        availability = await adapter.check(_evaluation(target_kind=TargetKind.HTTP))

        assert availability.checks[0].status is AvailabilityStatus.UNAVAILABLE
        assert availability.checks[0].detail == "the model is not available to this gateway profile"

    async def test_when_profile_has_no_gateway_url_expect_unknown(self) -> None:
        adapter = LiteLLMAvailabilityAdapter(_profiles(api_base=None))

        availability = await adapter.check(_evaluation(target_kind=TargetKind.HTTP))

        assert availability.checks[0].status is AvailabilityStatus.UNKNOWN

    async def test_when_aillm_runtime_exposes_target_expect_both_models_available(
        self, monkeypatch
    ) -> None:
        monkeypatch.setattr(StubAsyncClient, "requests", [])
        monkeypatch.setattr(
            StubAsyncClient,
            "response",
            httpx.Response(
                200,
                json={"data": [{"id": "openai/gpt-4.1-mini"}, {"id": "gemini-3.5-flash"}]},
            ),
        )
        monkeypatch.setattr(
            "evalscore.infrastructure.adapters.output.providers.litellm.availability_adapter.httpx.AsyncClient",
            StubAsyncClient,
        )
        adapter = LiteLLMAvailabilityAdapter(_aillm_profiles())

        availability = await adapter.check(_evaluation(target_kind=TargetKind.AILLM_RUNTIME))

        assert [check.status for check in availability.checks] == [
            AvailabilityStatus.AVAILABLE,
            AvailabilityStatus.AVAILABLE,
        ]
        assert StubAsyncClient.requests[-1] == (
            "https://runtime.example/v1/models",
            {"Authorization": "Bearer runtime-key"},
        )


def _profiles(api_base: str | None) -> ProviderProfilesSettings:
    return ProviderProfilesSettings(
        litellm_profiles={
            "gateway": LiteLLMProfile(api_key=SecretStr("gateway-key"), api_base=api_base)
        }
    )


def _aillm_profiles() -> ProviderProfilesSettings:
    return ProviderProfilesSettings(
        litellm_profiles={
            "gateway": LiteLLMProfile(
                api_key=SecretStr("gateway-key"), api_base="https://gateway.example"
            )
        },
        aillm_runtime_profiles={
            "runtime": AillmRuntimeProfile(
                api_key=SecretStr("runtime-key"), api_base="https://runtime.example"
            )
        },
    )


def _evaluation(target_kind: TargetKind) -> Evaluation:
    return Evaluation(
        identifier=uuid4(),
        name="Availability check",
        description=None,
        target=TargetConfiguration(
            kind=target_kind,
            profile=(
                "gateway"
                if target_kind is TargetKind.LITELLM
                else "runtime"
                if target_kind is TargetKind.AILLM_RUNTIME
                else "http-target"
            ),
            model=(
                "openai/gpt-4.1-mini"
                if target_kind is TargetKind.LITELLM
                else "gemini-3.5-flash"
                if target_kind is TargetKind.AILLM_RUNTIME
                else None
            ),
        ),
        evaluator=EvaluatorConfiguration(
            profile="gateway",
            model="openai/gpt-4.1-mini",
            metric=DeepEvalMetricKind.G_EVAL,
            criteria="The response is correct.",
            threshold=0.8,
        ),
        repetitions=1,
        concurrency=1,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )

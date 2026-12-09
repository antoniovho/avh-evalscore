"""Configured judge/target profiles and their live model catalogues, per provider."""

import httpx

from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.catalog import (
    JudgeProfileDescriptor,
    JudgeProvider,
    ProfileModels,
    TargetProfileDescriptor,
)
from evalscore.config import (
    AzureOpenAIJudgeProfile,
    LiteLLMJudgeProfile,
    OllamaJudgeProfile,
    OpenAIJudgeProfile,
    ProviderProfilesSettings,
)
from evalscore.domain.model.evaluations.evaluation import TargetKind

_TIMEOUT_SECONDS = 10.0
_OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"


class ProviderProfileCatalogAdapter(ProfileCatalogPort):
    """Read profiles from the environment settings and models from each provider."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    def judge_profiles(self) -> tuple[JudgeProfileDescriptor, ...]:
        return tuple(
            JudgeProfileDescriptor(name=name, provider=JudgeProvider(profile.provider))
            for name, profile in sorted(self._profiles.judge_profiles.items())
        )

    def target_profiles(
        self, kind: TargetKind | None = None
    ) -> tuple[TargetProfileDescriptor, ...]:
        profiles_by_kind = {
            TargetKind.LITELLM: self._profiles.litellm_profiles,
            TargetKind.HTTP: self._profiles.http_target_profiles,
            TargetKind.AILLM_RUNTIME: self._profiles.aillm_runtime_profiles,
        }
        return tuple(
            TargetProfileDescriptor(name=name, kind=target_kind)
            for target_kind, profiles in profiles_by_kind.items()
            if kind is None or kind is target_kind
            for name in sorted(profiles)
        )

    async def judge_models(self, profile: str) -> ProfileModels | None:
        judge = self._profiles.judge_profiles.get(profile)
        if judge is None:
            return None
        if isinstance(judge, LiteLLMJudgeProfile):
            if judge.api_base is None:
                return _unknown(profile, "the profile does not define a LiteLLM Gateway URL")
            return await _openai_compatible_models(
                profile,
                f"{str(judge.api_base).rstrip('/')}/v1/models",
                judge.api_key.get_secret_value(),
                "the LiteLLM Gateway",
            )
        if isinstance(judge, OpenAIJudgeProfile):
            base_url = str(judge.base_url) if judge.base_url else _OPENAI_DEFAULT_BASE_URL
            return await _openai_compatible_models(
                profile,
                f"{base_url.rstrip('/')}/models",
                judge.api_key.get_secret_value(),
                "the OpenAI API",
            )
        if isinstance(judge, AzureOpenAIJudgeProfile):
            if not judge.deployments:
                return _unknown(profile, "the profile does not list its Azure OpenAI deployments")
            return ProfileModels(
                profile=profile,
                status=AvailabilityStatus.AVAILABLE,
                models=tuple(judge.deployments),
            )
        if isinstance(judge, OllamaJudgeProfile):
            return await _ollama_models(profile, str(judge.base_url))
        return _unknown(profile, "the judge provider cannot expose a model catalogue")

    async def target_models(self, kind: TargetKind, profile: str) -> ProfileModels | None:
        if kind is TargetKind.LITELLM:
            litellm = self._profiles.litellm_profiles.get(profile)
            if litellm is None:
                return None
            if litellm.api_base is None:
                return _unknown(profile, "the profile does not define a LiteLLM Gateway URL")
            return await _openai_compatible_models(
                profile,
                f"{str(litellm.api_base).rstrip('/')}/v1/models",
                litellm.api_key.get_secret_value(),
                "the LiteLLM Gateway",
            )
        if kind is TargetKind.AILLM_RUNTIME:
            runtime = self._profiles.aillm_runtime_profiles.get(profile)
            if runtime is None:
                return None
            return await _openai_compatible_models(
                profile,
                f"{str(runtime.api_base).rstrip('/')}/v1/models",
                runtime.api_key.get_secret_value(),
                "the AILLM Runtime",
            )
        if profile not in self._profiles.http_target_profiles:
            return None
        return _unknown(profile, "HTTP targets do not expose a model catalogue")


async def _openai_compatible_models(
    profile: str, url: str, api_key: str, provider_name: str
) -> ProfileModels:
    payload = await _get_json(profile, url, {"Authorization": f"Bearer {api_key}"}, provider_name)
    if isinstance(payload, ProfileModels):
        return payload
    data = payload.get("data") if isinstance(payload, dict) else None
    return _available(profile, data, "id")


async def _ollama_models(profile: str, base_url: str) -> ProfileModels:
    payload = await _get_json(profile, f"{base_url.rstrip('/')}/api/tags", {}, "Ollama")
    if isinstance(payload, ProfileModels):
        return payload
    models = payload.get("models") if isinstance(payload, dict) else None
    return _available(profile, models, "name")


async def _get_json(
    profile: str, url: str, headers: dict[str, str], provider_name: str
) -> object | ProfileModels:
    try:
        async with httpx.AsyncClient(follow_redirects=False, timeout=_TIMEOUT_SECONDS) as client:
            response = await client.get(url, headers=headers)
    except httpx.HTTPError:
        return _unavailable(profile, f"{provider_name} did not respond")
    if response.status_code != 200:
        return _unavailable(profile, f"{provider_name} returned HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError:
        return _unavailable(profile, f"{provider_name} returned an invalid model catalogue")


def _available(profile: str, items: object, key: str) -> ProfileModels:
    identifiers = (
        sorted(
            {
                identifier
                for item in items
                if isinstance(item, dict)
                for identifier in (item.get(key),)
                if isinstance(identifier, str) and identifier
            }
        )
        if isinstance(items, list)
        else []
    )
    return ProfileModels(
        profile=profile, status=AvailabilityStatus.AVAILABLE, models=tuple(identifiers)
    )


def _unknown(profile: str, detail: str) -> ProfileModels:
    return ProfileModels(profile=profile, status=AvailabilityStatus.UNKNOWN, detail=detail)


def _unavailable(profile: str, detail: str) -> ProfileModels:
    return ProfileModels(profile=profile, status=AvailabilityStatus.UNAVAILABLE, detail=detail)

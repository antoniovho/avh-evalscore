import httpx

from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.services.availability import (
    AvailabilityStatus,
    EvaluationAvailability,
    ModelAvailability,
)
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetKind,
)
from evalscore.infrastructure.adapters.output.providers.common.configuration import (
    _get_aillm_runtime_profile,
    _get_litellm_profile,
    _required_target_model,
)


class LiteLLMAvailabilityAdapter(EvaluationAvailabilityPort):
    """Check LiteLLM model visibility without exposing gateway protocol to use cases."""

    def __init__(self, profiles: ProviderProfilesSettings) -> None:
        self._profiles = profiles

    async def check(self, evaluation: Evaluation) -> EvaluationAvailability:
        """Check the judge and, when applicable, the LiteLLM target model."""
        cache: dict[tuple[str, str], ModelAvailability] = {}

        async def check_model(role: str, profile_name: str, model: str) -> ModelAvailability:
            cached = cache.get((profile_name, model))
            if cached is None:
                cached = await self._check_model(role, profile_name, model)
                cache[(profile_name, model)] = cached
            return ModelAvailability(
                role=role,
                profile=cached.profile,
                model=cached.model,
                status=cached.status,
                detail=cached.detail,
            )

        checks = [
            await check_model(
                role="judge",
                profile_name=evaluation.evaluator.profile,
                model=evaluation.evaluator.model,
            )
        ]
        if evaluation.target.kind is TargetKind.LITELLM:
            checks.append(
                await check_model(
                    role="target",
                    profile_name=evaluation.target.profile,
                    model=_required_target_model(evaluation),
                )
            )
        elif evaluation.target.kind is TargetKind.AILLM_RUNTIME:
            checks.append(
                await self._check_aillm_runtime_model(
                    evaluation.target.profile,
                    _required_target_model(evaluation),
                )
            )
        return EvaluationAvailability(checks=tuple(checks))

    async def _check_model(self, role: str, profile_name: str, model: str) -> ModelAvailability:
        try:
            profile = _get_litellm_profile(self._profiles, profile_name)
        except RuntimeError as error:
            return ModelAvailability(
                role=role,
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail=str(error),
            )
        if profile.api_base is None:
            return ModelAvailability(
                role=role,
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNKNOWN,
                detail="the profile does not define a LiteLLM Gateway URL",
            )
        models_url = f"{str(profile.api_base).rstrip('/')}/v1/models"
        headers = {"Authorization": f"Bearer {profile.api_key.get_secret_value()}"}
        try:
            async with httpx.AsyncClient(follow_redirects=False, timeout=10.0) as client:
                response = await client.get(models_url, headers=headers)
        except httpx.HTTPError:
            return ModelAvailability(
                role=role,
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail="the LiteLLM Gateway did not respond",
            )
        if response.status_code != 200:
            return ModelAvailability(
                role=role,
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail=f"the LiteLLM Gateway returned HTTP {response.status_code}",
            )
        if model not in _model_identifiers(response.json()):
            return ModelAvailability(
                role=role,
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail="the model is not available to this gateway profile",
            )
        return ModelAvailability(
            role=role,
            profile=profile_name,
            model=model,
            status=AvailabilityStatus.AVAILABLE,
        )

    async def _check_aillm_runtime_model(
        self,
        profile_name: str,
        model: str,
    ) -> ModelAvailability:
        try:
            profile = _get_aillm_runtime_profile(self._profiles, profile_name)
        except RuntimeError as error:
            return ModelAvailability(
                role="target",
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail=str(error),
            )
        try:
            async with httpx.AsyncClient(follow_redirects=False, timeout=10.0) as client:
                response = await client.get(
                    f"{str(profile.api_base).rstrip('/')}/v1/models",
                    headers={"Authorization": f"Bearer {profile.api_key.get_secret_value()}"},
                )
        except httpx.HTTPError:
            return ModelAvailability(
                role="target",
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail="the AILLM Runtime did not respond",
            )
        if response.status_code != 200:
            return ModelAvailability(
                role="target",
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail=f"the AILLM Runtime returned HTTP {response.status_code}",
            )
        if model not in _model_identifiers(response.json()):
            return ModelAvailability(
                role="target",
                profile=profile_name,
                model=model,
                status=AvailabilityStatus.UNAVAILABLE,
                detail="the model is not available to this runtime profile",
            )
        return ModelAvailability(
            role="target",
            profile=profile_name,
            model=model,
            status=AvailabilityStatus.AVAILABLE,
        )


def _model_identifiers(payload: object) -> set[str]:
    """Extract OpenAI-compatible model identifiers from a LiteLLM model catalogue."""
    if not isinstance(payload, dict):
        return set()
    data = payload.get("data")
    if not isinstance(data, list):
        return set()
    return {
        identifier
        for item in data
        if isinstance(item, dict)
        for identifier in (item.get("id"),)
        if isinstance(identifier, str)
    }

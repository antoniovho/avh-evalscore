"""Provider-neutral preflight of the judge and target models of an evaluation."""

from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.services.availability import (
    AvailabilityStatus,
    EvaluationAvailability,
    ModelAvailability,
)
from evalscore.application.services.catalog import ProfileModels
from evalscore.domain.model.evaluations.evaluation import Evaluation, TargetKind


class ProviderAvailabilityAdapter(EvaluationAvailabilityPort):
    """Check model visibility through each profile's live model catalogue."""

    def __init__(self, catalog: ProfileCatalogPort) -> None:
        self._catalog = catalog

    async def check(
        self, evaluation: Evaluation, *, include_target: bool = True
    ) -> EvaluationAvailability:
        """Check the scorecard judge, when configured, and any target model."""
        judge = evaluation.scorecard.judge
        checks = []
        if judge is not None:
            checks.append(
                _availability(
                    "judge",
                    judge.profile,
                    judge.model,
                    await self._catalog.judge_models(judge.profile),
                    f"judge profile '{judge.profile}' is not configured",
                )
            )
        target = evaluation.target
        if include_target and target.kind is not TargetKind.HTTP and target.model is not None:
            checks.append(
                _availability(
                    "target",
                    target.profile,
                    target.model,
                    await self._catalog.target_models(target.kind, target.profile),
                    f"{target.kind.value} target profile '{target.profile}' is not configured",
                )
            )
        return EvaluationAvailability(checks=tuple(checks))


def _availability(
    role: str, profile: str, model: str, models: ProfileModels | None, missing_detail: str
) -> ModelAvailability:
    if models is None:
        return ModelAvailability(
            role=role,
            profile=profile,
            model=model,
            status=AvailabilityStatus.UNAVAILABLE,
            detail=missing_detail,
        )
    if models.status is not AvailabilityStatus.AVAILABLE:
        return ModelAvailability(
            role=role, profile=profile, model=model, status=models.status, detail=models.detail
        )
    # Ollama reports untagged models with their implicit ":latest" tag.
    if model in models.models or f"{model}:latest" in models.models:
        return ModelAvailability(
            role=role, profile=profile, model=model, status=AvailabilityStatus.AVAILABLE
        )
    return ModelAvailability(
        role=role,
        profile=profile,
        model=model,
        status=AvailabilityStatus.UNAVAILABLE,
        detail="the model is not available to this profile",
    )

from avh_evalscore_server.models.judge_profile_catalog import JudgeProfileCatalog
from avh_evalscore_server.models.metric_catalog import MetricCatalog
from avh_evalscore_server.models.profile_models import ProfileModels as ApiProfileModels
from avh_evalscore_server.models.target_profile_catalog import TargetProfileCatalog

from evalscore.application.services.catalog import (
    JudgeProfileDescriptor,
    ProfileModels,
    TargetProfileDescriptor,
)
from evalscore.domain.model.evaluations.metric_catalog import MetricDefinition


class CatalogRestMapper:
    """Map catalog values to the generated REST models."""

    @staticmethod
    def to_metric_catalog(metrics: tuple[MetricDefinition, ...]) -> MetricCatalog:
        return MetricCatalog.from_dict(
            {
                "data": [
                    {
                        "kind": metric.kind.value,
                        "name": metric.name,
                        "family": metric.family.value,
                        "description": metric.description,
                        "requiresJudge": metric.requires_judge,
                        "caseRequirements": [
                            {
                                "caseKind": requirement.case_kind.value,
                                "requiredFields": [
                                    field.value for field in requirement.required_fields
                                ],
                            }
                            for requirement in metric.case_requirements
                        ],
                        "parameters": [
                            {
                                "name": parameter.name,
                                "type": parameter.type.value,
                                "isRequired": parameter.is_required,
                                "description": parameter.description,
                            }
                            for parameter in metric.parameters
                        ],
                    }
                    for metric in metrics
                ]
            }
        )

    @staticmethod
    def to_judge_profile_catalog(
        profiles: tuple[JudgeProfileDescriptor, ...],
    ) -> JudgeProfileCatalog:
        return JudgeProfileCatalog.from_dict(
            {
                "data": [
                    {"name": profile.name, "provider": profile.provider.value}
                    for profile in profiles
                ]
            }
        )

    @staticmethod
    def to_target_profile_catalog(
        profiles: tuple[TargetProfileDescriptor, ...],
    ) -> TargetProfileCatalog:
        return TargetProfileCatalog.from_dict(
            {
                "data": [
                    {
                        "name": profile.name,
                        "kind": profile.kind.value,
                        "modelSelection": profile.model_selection,
                    }
                    for profile in profiles
                ]
            }
        )

    @staticmethod
    def to_profile_models(models: ProfileModels) -> ApiProfileModels:
        return ApiProfileModels.from_dict(
            {
                "profile": models.profile,
                "status": models.status.value,
                "detail": models.detail,
                "models": [{"id": identifier} for identifier in models.models],
            }
        )

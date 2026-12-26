"""Controller implementing the generated catalog API."""

from avh_evalscore_server.apis.catalog_api_base import BaseCatalogApi

from evalscore.application.ports.input.catalog.get_target_profile_prompt_port import (
    GetTargetProfilePromptPort,
)
from evalscore.application.ports.input.catalog.list_judge_profile_models_port import (
    ListJudgeProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_judge_profiles_port import (
    ListJudgeProfilesPort,
)
from evalscore.application.ports.input.catalog.list_metrics_port import ListMetricsPort
from evalscore.application.ports.input.catalog.list_target_profile_models_port import (
    ListTargetProfileModelsPort,
)
from evalscore.application.ports.input.catalog.list_target_profile_prompts_port import (
    ListTargetProfilePromptsPort,
)
from evalscore.application.ports.input.catalog.list_target_profiles_port import (
    ListTargetProfilesPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.infrastructure.adapters.input.rest.catalog.catalog_mapper import CatalogRestMapper
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value
from evalscore.infrastructure.adapters.input.rest.prompts.prompt_mapper import PromptRestMapper


class CatalogController(BaseCatalogApi):
    """Delegate generated catalog endpoints to catalog use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._metrics = injector.inject(ListMetricsPort)
        self._judge_profiles = injector.inject(ListJudgeProfilesPort)
        self._judge_models = injector.inject(ListJudgeProfileModelsPort)
        self._target_profiles = injector.inject(ListTargetProfilesPort)
        self._target_models = injector.inject(ListTargetProfileModelsPort)
        self._target_prompts = injector.inject(ListTargetProfilePromptsPort)
        self._target_prompt = injector.inject(GetTargetProfilePromptPort)

    async def list_catalog_metrics(self):
        return CatalogRestMapper.to_metric_catalog(self._metrics.execute())

    async def list_judge_profiles(self):
        return CatalogRestMapper.to_judge_profile_catalog(self._judge_profiles.execute())

    async def list_judge_profile_models(
        self,
        profileName,  # NOSONAR
    ):
        return CatalogRestMapper.to_profile_models(await self._judge_models.execute(profileName))

    async def list_target_profiles(self, kind):
        target_kind = TargetKind(enum_value(kind)) if kind else None
        return CatalogRestMapper.to_target_profile_catalog(
            self._target_profiles.execute(target_kind)
        )

    async def list_target_profile_models(
        self,
        targetKind,  # NOSONAR
        profileName,  # NOSONAR
    ):
        models = await self._target_models.execute(TargetKind(enum_value(targetKind)), profileName)
        return CatalogRestMapper.to_profile_models(models)

    async def list_target_profile_prompts(
        self,
        targetKind,  # NOSONAR
        profileName,  # NOSONAR
    ):
        prompts = await self._target_prompts.execute(
            TargetKind(enum_value(targetKind)), profileName
        )
        return PromptRestMapper.to_profile_prompts(prompts)

    async def get_target_profile_prompt(
        self,
        targetKind,  # NOSONAR
        profileName,  # NOSONAR
        promptId,  # NOSONAR
    ):
        prompt = await self._target_prompt.execute(
            TargetKind(enum_value(targetKind)), profileName, promptId
        )
        return PromptRestMapper.to_remote_prompt(prompt)

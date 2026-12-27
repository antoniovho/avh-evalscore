from evalscore.application.ports.input.catalog.list_target_profile_prompts_port import (
    ListTargetProfilePromptsPort,
)
from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.services.prompts import ProfilePrompts
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class ListTargetProfilePromptsUseCase(ListTargetProfilePromptsPort):
    """Read the live prompt registry of one target profile."""

    def __init__(self, registry: RemotePromptRegistryPort) -> None:
        self._registry = registry

    async def execute(self, kind: TargetKind, profile: str) -> ProfilePrompts:
        """Return the prompts visible to a target profile."""
        prompts = await self._registry.list_prompts(kind, profile)
        if prompts is None:
            raise EntityNotFoundError("target profile", profile, scope=f"{kind.value} targets")
        return prompts

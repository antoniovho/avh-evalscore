from evalscore.application.ports.input.catalog.get_target_profile_prompt_port import (
    GetTargetProfilePromptPort,
)
from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.services.prompts import RemotePrompt
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import is_valid_prompt_identifier


class GetTargetProfilePromptUseCase(GetTargetProfilePromptPort):
    """Read one prompt live from the registry of a target profile."""

    def __init__(self, registry: RemotePromptRegistryPort) -> None:
        self._registry = registry

    async def execute(self, kind: TargetKind, profile: str, prompt_id: str) -> RemotePrompt:
        """Return the prompt; the registry raises when it cannot be read."""
        if not is_valid_prompt_identifier(prompt_id):
            raise ValidationError("promptId is not a valid prompt identifier")
        return await self._registry.get_prompt(kind, profile, prompt_id)

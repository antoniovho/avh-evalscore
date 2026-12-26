from typing import Protocol

from evalscore.application.services.prompts import ProfilePrompts, RemotePrompt
from evalscore.domain.model.evaluations.evaluation import TargetKind


class RemotePromptRegistryPort(Protocol):
    """Reads prompts live from the registry behind a target profile."""

    async def list_prompts(self, kind: TargetKind, profile: str) -> ProfilePrompts | None:
        """List the prompts of a target profile, or ``None`` when it is not configured."""
        ...

    async def get_prompt(self, kind: TargetKind, profile: str, prompt_id: str) -> RemotePrompt:
        """Read one prompt; a ``.vN`` suffix in ``prompt_id`` selects that version.

        Raises ``EntityNotFoundError`` when the profile or the prompt does not exist,
        ``ValidationError`` when the profile cannot expose prompts and
        ``EvaluationConfigurationUnavailableError`` when the provider fails.
        """
        ...

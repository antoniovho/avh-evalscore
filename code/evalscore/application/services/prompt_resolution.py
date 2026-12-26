"""Resolve the prompt referenced by a target and pin its version for a run."""

from collections.abc import Iterable
from copy import deepcopy
from dataclasses import dataclass, replace
from uuid import UUID

from evalscore.application.ports.output.persistence.prompts.prompt_repository_port import (
    PromptRepositoryPort,
)
from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.domain.model.evaluations.evaluation import Evaluation, TargetConfiguration
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSnapshot, PromptSource
from evalscore.domain.model.prompts.prompt_template import text_sha256, text_variables


@dataclass(frozen=True)
class PinnedPrompt:
    """Evaluation snapshot whose prompt reference is fixed to the resolved version."""

    evaluation: Evaluation
    prompt_snapshot: PromptSnapshot | None


class PromptResolver:
    """Pin the prompt of a target so every attempt of a run uses the same version."""

    def __init__(
        self,
        prompt_repository: PromptRepositoryPort,
        registry: RemotePromptRegistryPort,
        clock: ClockPort,
    ) -> None:
        self._prompt_repository = prompt_repository
        self._registry = registry
        self._clock = clock

    async def pin(
        self, evaluation: Evaluation, evaluation_cases: Iterable[EvaluationCase]
    ) -> PinnedPrompt:
        """Return a copy of the evaluation with its prompt pinned and the prompt snapshot.

        Raises ``ValidationError`` when the prompt or its version does not exist, or when a
        LOCAL template uses variables some case does not define.
        """
        snapshot = deepcopy(evaluation)
        reference = evaluation.target.prompt
        if reference is None:
            return PinnedPrompt(evaluation=snapshot, prompt_snapshot=None)
        prompt_snapshot = await self._resolve(evaluation.target, reference)
        _require_case_variables(prompt_snapshot, evaluation_cases)
        snapshot.target = replace(
            evaluation.target, prompt=reference.pinned(prompt_snapshot.version)
        )
        return PinnedPrompt(evaluation=snapshot, prompt_snapshot=prompt_snapshot)

    async def _resolve(self, target: TargetConfiguration, reference: PromptRef) -> PromptSnapshot:
        if reference.source is PromptSource.LOCAL:
            return await self._resolve_local(reference)
        return await self._resolve_remote(target, reference)

    async def _resolve_local(self, reference: PromptRef) -> PromptSnapshot:
        prompt_id = UUID(reference.prompt_id)
        prompt = await self._prompt_repository.find_by_id(prompt_id)
        if prompt is None:
            raise ValidationError(f"LOCAL prompt '{reference.prompt_id}' does not exist")
        version_number = reference.version or prompt.latest_version
        version = await self._prompt_repository.find_version(prompt_id, version_number)
        if version is None:
            raise ValidationError(
                f"LOCAL prompt '{reference.prompt_id}' has no version {version_number}"
            )
        return PromptSnapshot(
            source=PromptSource.LOCAL,
            prompt_id=reference.prompt_id,
            version=version.version,
            resolved_at=self._clock.now(),
            name=prompt.name,
            messages=version.messages,
            variables=version.variables,
            content_sha256=version.content_sha256,
        )

    async def _resolve_remote(
        self, target: TargetConfiguration, reference: PromptRef
    ) -> PromptSnapshot:
        remote_id = (
            f"{reference.prompt_id}.v{reference.version}"
            if reference.version is not None
            else reference.prompt_id
        )
        try:
            remote = await self._registry.get_prompt(target.kind, target.profile, remote_id)
        except EntityNotFoundError as error:
            raise ValidationError(
                f"LITELLM prompt '{remote_id}' was not found for profile '{target.profile}'"
            ) from error
        template = remote.template
        return PromptSnapshot(
            source=PromptSource.LITELLM,
            prompt_id=reference.prompt_id,
            version=remote.version,
            resolved_at=self._clock.now(),
            template=template,
            variables=text_variables((template,)) if template is not None else (),
            content_sha256=text_sha256(template) if template is not None else None,
        )


def _require_case_variables(
    prompt_snapshot: PromptSnapshot, evaluation_cases: Iterable[EvaluationCase]
) -> None:
    for evaluation_case in evaluation_cases:
        missing = prompt_snapshot.missing_variables(evaluation_case.details.variables)
        if missing:
            raise ValidationError(
                f"case '{evaluation_case.identifier}' does not define the prompt variables: "
                f"{', '.join(missing)}"
            )

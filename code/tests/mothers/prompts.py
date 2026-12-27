from dataclasses import replace
from uuid import UUID

from evalscore.application.queries.prompts import (
    ListPromptsQuery,
    ListPromptVersionsQuery,
    PromptPage,
    PromptVersionPage,
)
from evalscore.application.services.availability import AvailabilityStatus
from evalscore.application.services.prompt_resolution import PromptResolver
from evalscore.application.services.prompts import ProfilePrompts, RemotePrompt
from evalscore.domain.model.evaluations.evaluation import TargetKind
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_reference import PromptSnapshot, PromptSource
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from tests.mothers.application import FIXED_TIME, FixedClock

PROMPT_ID = UUID("00000000-0000-0000-0000-0000000000a1")
SUPPORT_MESSAGES = (
    PromptMessage(role=PromptRole.SYSTEM, content="You help {{customerName}} with {{topic}}."),
)


class InMemoryPromptRepository:
    def __init__(self) -> None:
        self.prompts: dict[UUID, Prompt] = {}
        self.versions: dict[tuple[UUID, int], PromptVersion] = {}

    async def save(self, prompt: Prompt, version: PromptVersion | None = None) -> Prompt:
        self.prompts[prompt.identifier] = replace(prompt)
        if version is not None:
            self.versions[(prompt.identifier, version.version)] = version
        return prompt

    async def find_by_id(self, identifier: UUID) -> Prompt | None:
        prompt = self.prompts.get(identifier)
        return replace(prompt) if prompt is not None else None

    async def find_page(self, query: ListPromptsQuery) -> PromptPage:
        data = tuple(self.prompts.values())
        return PromptPage(data=data, offset=query.offset, limit=query.limit, total=len(data))

    async def find_version(self, prompt_id: UUID, version: int) -> PromptVersion | None:
        return self.versions.get((prompt_id, version))

    async def find_versions_page(self, query: ListPromptVersionsQuery) -> PromptVersionPage:
        data = tuple(
            version for (owner, _), version in self.versions.items() if owner == query.prompt_id
        )
        return PromptVersionPage(data=data, offset=query.offset, limit=query.limit, total=len(data))


class StubRemotePromptRegistry:
    def __init__(self, prompts: dict[str, RemotePrompt] | None = None) -> None:
        self.prompts = prompts or {}
        self.requested: list[str] = []

    async def list_prompts(self, kind: TargetKind, profile: str) -> ProfilePrompts | None:
        if kind is not TargetKind.LITELLM:
            return None
        return ProfilePrompts(profile=profile, status=AvailabilityStatus.AVAILABLE)

    async def get_prompt(self, kind: TargetKind, profile: str, prompt_id: str) -> RemotePrompt:
        self.requested.append(prompt_id)
        if prompt_id not in self.prompts:
            raise EntityNotFoundError("prompt", prompt_id)
        return self.prompts[prompt_id]


def a_prompt_resolver(
    repository: InMemoryPromptRepository | None = None,
    registry: StubRemotePromptRegistry | None = None,
) -> PromptResolver:
    return PromptResolver(
        repository or InMemoryPromptRepository(),
        registry or StubRemotePromptRegistry(),
        FixedClock(),
    )


async def a_stored_prompt(
    repository: InMemoryPromptRepository, versions: int = 1
) -> tuple[Prompt, list[PromptVersion]]:
    prompt = Prompt(
        identifier=PROMPT_ID,
        name="support-agent",
        description=None,
        latest_version=0,
        created_at=FIXED_TIME,
        updated_at=FIXED_TIME,
    )
    created = []
    for number in range(versions):
        messages = (
            SUPPORT_MESSAGES
            if number == 0
            else (PromptMessage(role=PromptRole.SYSTEM, content=f"Version {number + 1}."),)
        )
        version = prompt.add_version(messages, PromptVersionOrigin.MANUAL, FIXED_TIME)
        await repository.save(prompt, version)
        created.append(version)
    return prompt, created


def a_local_prompt_snapshot() -> PromptSnapshot:
    return PromptSnapshot(
        source=PromptSource.LOCAL,
        prompt_id=str(PROMPT_ID),
        version=1,
        resolved_at=FIXED_TIME,
        name="support-agent",
        messages=SUPPORT_MESSAGES,
        variables=("customerName", "topic"),
    )

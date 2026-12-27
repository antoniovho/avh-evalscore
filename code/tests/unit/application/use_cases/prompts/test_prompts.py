import pytest

from evalscore.application.commands.prompts import (
    CreatePromptCommand,
    CreatePromptVersionCommand,
    UpdatePromptCommand,
)
from evalscore.application.queries.prompts import ListPromptsQuery, ListPromptVersionsQuery
from evalscore.application.use_cases.prompts.create_prompt_use_case import CreatePromptUseCase
from evalscore.application.use_cases.prompts.create_prompt_version_use_case import (
    CreatePromptVersionUseCase,
)
from evalscore.application.use_cases.prompts.get_prompt_use_case import GetPromptUseCase
from evalscore.application.use_cases.prompts.get_prompt_version_use_case import (
    GetPromptVersionUseCase,
)
from evalscore.application.use_cases.prompts.list_prompt_versions_use_case import (
    ListPromptVersionsUseCase,
)
from evalscore.application.use_cases.prompts.list_prompts_use_case import ListPromptsUseCase
from evalscore.application.use_cases.prompts.update_prompt_use_case import UpdatePromptUseCase
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.prompts.prompt import PromptVersionOrigin
from tests.mothers.application import FIXED_TIME, FixedClock, SequenceIdentifiers
from tests.mothers.prompts import (
    PROMPT_ID,
    SUPPORT_MESSAGES,
    InMemoryPromptRepository,
    a_stored_prompt,
)


class TestCreatePromptUseCase:
    async def test_when_prompt_is_created_expect_it_stored_with_version_one(self) -> None:
        repository = InMemoryPromptRepository()
        use_case = CreatePromptUseCase(repository, FixedClock(), SequenceIdentifiers([PROMPT_ID]))

        prompt = await use_case.execute(
            CreatePromptCommand(
                name="support-agent",
                description="Support",
                messages=SUPPORT_MESSAGES,
                notes="initial",
                author="ana",
            )
        )

        version = repository.versions[(PROMPT_ID, 1)]
        assert (prompt.identifier, prompt.latest_version, prompt.created_at) == (
            PROMPT_ID,
            1,
            FIXED_TIME,
        )
        assert (version.messages, version.notes, version.author) == (
            SUPPORT_MESSAGES,
            "initial",
            "ana",
        )


class TestUpdatePromptUseCase:
    async def test_when_prompt_is_updated_expect_metadata_replaced_and_versions_kept(
        self,
    ) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository)

        prompt = await UpdatePromptUseCase(repository, FixedClock()).execute(
            PROMPT_ID, UpdatePromptCommand(name="billing-agent", description=None)
        )

        assert (prompt.name, prompt.latest_version) == ("billing-agent", 1)
        assert repository.prompts[PROMPT_ID].name == "billing-agent"


class TestCreatePromptVersionUseCase:
    async def test_when_version_is_added_expect_next_number_persisted(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository)

        version = await CreatePromptVersionUseCase(repository, FixedClock()).execute(
            PROMPT_ID,
            CreatePromptVersionCommand(
                messages=SUPPORT_MESSAGES, origin=PromptVersionOrigin.OPTIMIZER
            ),
        )

        assert version.version == 2
        assert repository.prompts[PROMPT_ID].latest_version == 2
        assert repository.versions[(PROMPT_ID, 2)].origin is PromptVersionOrigin.OPTIMIZER


class TestPromptQueries:
    async def test_when_prompts_are_listed_expect_repository_page(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository)

        page = await ListPromptsUseCase(repository).execute(ListPromptsQuery(offset=0, limit=10))

        assert [prompt.identifier for prompt in page.data] == [PROMPT_ID]

    async def test_when_versions_are_listed_expect_only_that_prompt_versions(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository, versions=2)

        page = await ListPromptVersionsUseCase(repository).execute(
            ListPromptVersionsQuery(prompt_id=PROMPT_ID, offset=0, limit=10)
        )

        assert [version.version for version in page.data] == [1, 2]

    async def test_when_version_exists_expect_it_returned(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository, versions=2)

        version = await GetPromptVersionUseCase(repository).execute(PROMPT_ID, 2)

        assert version.version == 2

    async def test_when_version_is_missing_expect_not_found(self) -> None:
        repository = InMemoryPromptRepository()
        await a_stored_prompt(repository)

        with pytest.raises(EntityNotFoundError, match="prompt version"):
            await GetPromptVersionUseCase(repository).execute(PROMPT_ID, 9)

    @pytest.mark.parametrize(
        "operation",
        [
            lambda repository: GetPromptUseCase(repository).execute(PROMPT_ID),
            lambda repository: GetPromptVersionUseCase(repository).execute(PROMPT_ID, 1),
            lambda repository: ListPromptVersionsUseCase(repository).execute(
                ListPromptVersionsQuery(prompt_id=PROMPT_ID, offset=0, limit=10)
            ),
            lambda repository: UpdatePromptUseCase(repository, FixedClock()).execute(
                PROMPT_ID, UpdatePromptCommand(name="x", description=None)
            ),
            lambda repository: CreatePromptVersionUseCase(repository, FixedClock()).execute(
                PROMPT_ID, CreatePromptVersionCommand(messages=SUPPORT_MESSAGES)
            ),
        ],
        ids=["get", "get-version", "list-versions", "update", "create-version"],
    )
    async def test_when_prompt_is_missing_expect_not_found(self, operation) -> None:
        with pytest.raises(EntityNotFoundError, match="prompt"):
            await operation(InMemoryPromptRepository())

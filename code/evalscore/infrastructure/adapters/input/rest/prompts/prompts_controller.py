"""Controller implementing the generated prompts API."""

from avh_evalscore_server.apis.prompts_api_base import BasePromptsApi

from evalscore.application.ports.input.prompts.create_prompt_port import CreatePromptPort
from evalscore.application.ports.input.prompts.create_prompt_version_port import (
    CreatePromptVersionPort,
)
from evalscore.application.ports.input.prompts.get_prompt_port import GetPromptPort
from evalscore.application.ports.input.prompts.get_prompt_version_port import (
    GetPromptVersionPort,
)
from evalscore.application.ports.input.prompts.list_prompt_versions_port import (
    ListPromptVersionsPort,
)
from evalscore.application.ports.input.prompts.list_prompts_port import ListPromptsPort
from evalscore.application.ports.input.prompts.update_prompt_port import UpdatePromptPort
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.http.security import current_subject
from evalscore.infrastructure.adapters.input.rest.prompts.prompt_mapper import PromptRestMapper


class PromptsController(BasePromptsApi):
    """Delegate generated prompt endpoints to prompt registry use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._create = injector.inject(CreatePromptPort)
        self._get = injector.inject(GetPromptPort)
        self._list = injector.inject(ListPromptsPort)
        self._update = injector.inject(UpdatePromptPort)
        self._create_version = injector.inject(CreatePromptVersionPort)
        self._get_version = injector.inject(GetPromptVersionPort)
        self._list_versions = injector.inject(ListPromptVersionsPort)

    async def list_prompts(self, offset, limit, order, sort_by, name):
        query = PromptRestMapper.to_list_prompts_query(offset, limit, order, sort_by, name)
        return PromptRestMapper.to_prompt_page(await self._list.execute(query))

    async def create_prompt(self, create_prompt_request):
        command = PromptRestMapper.to_create_prompt_command(
            create_prompt_request, current_subject()
        )
        return PromptRestMapper.to_prompt(await self._create.execute(command))

    async def get_prompt(
        self,
        promptId,  # NOSONAR
    ):
        return PromptRestMapper.to_prompt(await self._get.execute(promptId))

    async def update_prompt(
        self,
        promptId,  # NOSONAR
        update_prompt_request,
    ):
        current = await self._get.execute(promptId)
        command = PromptRestMapper.to_update_prompt_command(current, update_prompt_request)
        return PromptRestMapper.to_prompt(await self._update.execute(promptId, command))

    async def list_prompt_versions(
        self,
        promptId,  # NOSONAR
        offset,
        limit,
        order,
    ):
        query = PromptRestMapper.to_list_versions_query(promptId, offset, limit, order)
        return PromptRestMapper.to_prompt_version_page(await self._list_versions.execute(query))

    async def create_prompt_version(
        self,
        promptId,  # NOSONAR
        create_prompt_version_request,
    ):
        command = PromptRestMapper.to_create_version_command(
            create_prompt_version_request, current_subject()
        )
        version = await self._create_version.execute(promptId, command)
        return PromptRestMapper.to_prompt_version(version)

    async def get_prompt_version(
        self,
        promptId,  # NOSONAR
        version,
    ):
        return PromptRestMapper.to_prompt_version(
            await self._get_version.execute(promptId, version)
        )

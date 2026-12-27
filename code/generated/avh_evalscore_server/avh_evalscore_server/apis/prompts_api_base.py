# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.create_prompt_request import CreatePromptRequest
from avh_evalscore_server.models.create_prompt_version_request import CreatePromptVersionRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.prompt import Prompt
from avh_evalscore_server.models.prompt_list_response import PromptListResponse
from avh_evalscore_server.models.prompt_sort_by import PromptSortBy
from avh_evalscore_server.models.prompt_version import PromptVersion
from avh_evalscore_server.models.prompt_version_list_response import PromptVersionListResponse
from avh_evalscore_server.models.sort_order import SortOrder
from avh_evalscore_server.models.update_prompt_request import UpdatePromptRequest
from avh_evalscore_server.security_api import get_token_bearerAuth

class BasePromptsApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BasePromptsApi.subclasses = BasePromptsApi.subclasses + (cls,)
    async def list_prompts(
        self,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
        sort_by: Annotated[Optional[PromptSortBy], Field(description="Field used to sort prompts.")],
        name: Annotated[Optional[Annotated[str, Field(strict=True, min_length=1, max_length=255)]], Field(description="Case-insensitive substring filter applied to prompt names.")]
,
    ) -> PromptListResponse:
        """Returns a paginated list of prompts in the local registry."""
        ...


    async def create_prompt(
        self,
        create_prompt_request: CreatePromptRequest,
    ) -> Prompt:
        """Creates a prompt with a unique name and its immutable version 1."""
        ...


    async def get_prompt(
        self,
        promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
,
    ) -> Prompt:
        """Returns the metadata and latest version number of a prompt."""
        ...


    async def update_prompt(
        self,
        promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
,
        update_prompt_request: UpdatePromptRequest,
    ) -> Prompt:
        """Updates the name or description of a prompt. Versions are never modified."""
        ...


    async def list_prompt_versions(
        self,
        promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
,
        offset: Annotated[Optional[Annotated[int, Field(ge=0)]], Field(description="Number of records to skip.")],
        limit: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Maximum records to return.")],
        order: Annotated[Optional[SortOrder], Field(description="Direction applied to the selected sort field.")],
    ) -> PromptVersionListResponse:
        """Returns a paginated list of the versions of a prompt sorted by version number."""
        ...


    async def create_prompt_version(
        self,
        promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
,
        create_prompt_version_request: CreatePromptVersionRequest,
    ) -> PromptVersion:
        """Appends an immutable version with the next version number to a prompt."""
        ...


    async def get_prompt_version(
        self,
        promptId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the prompt.")]
,
        version: Annotated[Annotated[int, Field(ge=1)], Field(description="Version number of the prompt.")],
    ) -> PromptVersion:
        """Returns the immutable content of one prompt version."""
        ...

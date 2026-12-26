from enum import Enum
from typing import Any
from uuid import UUID

from avh_evalscore_server.models.create_prompt_request import CreatePromptRequest
from avh_evalscore_server.models.create_prompt_version_request import CreatePromptVersionRequest
from avh_evalscore_server.models.pagination import Pagination
from avh_evalscore_server.models.profile_prompts import ProfilePrompts as ApiProfilePrompts
from avh_evalscore_server.models.prompt import Prompt as ApiPrompt
from avh_evalscore_server.models.prompt_list_response import PromptListResponse
from avh_evalscore_server.models.prompt_message import PromptMessage as ApiPromptMessage
from avh_evalscore_server.models.prompt_ref import PromptRef as ApiPromptRef
from avh_evalscore_server.models.prompt_version import PromptVersion as ApiPromptVersion
from avh_evalscore_server.models.prompt_version_list_response import PromptVersionListResponse
from avh_evalscore_server.models.remote_prompt import RemotePrompt as ApiRemotePrompt
from avh_evalscore_server.models.update_prompt_request import UpdatePromptRequest

from evalscore.application.commands.prompts import (
    CreatePromptCommand,
    CreatePromptVersionCommand,
    UpdatePromptCommand,
)
from evalscore.application.queries.prompts import (
    ListPromptsQuery,
    ListPromptVersionsQuery,
    PromptPage,
    PromptSortBy,
    PromptVersionPage,
)
from evalscore.application.services.prompts import ProfilePrompts, RemotePrompt
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSnapshot, PromptSource
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value, sort_order
from evalscore.infrastructure.adapters.input.rest.common.request_validation import invalid_request


class PromptRestMapper:
    """Map REST values for prompts, prompt references and prompt snapshots."""

    @staticmethod
    def to_create_prompt_command(
        request: CreatePromptRequest, author: str | None
    ) -> CreatePromptCommand:
        return CreatePromptCommand(
            name=request.name,
            description=request.description,
            messages=_messages_from_api(request.messages),
            origin=_origin(request.origin),
            notes=request.notes,
            author=author,
        )

    @staticmethod
    def to_update_prompt_command(
        current: Prompt, request: UpdatePromptRequest
    ) -> UpdatePromptCommand:
        fields = request.model_fields_set
        name = request.name if "name" in fields else current.name
        if name is None:
            raise invalid_request(("body", "name"), "name cannot be null")
        return UpdatePromptCommand(
            name=name,
            description=request.description if "description" in fields else current.description,
        )

    @staticmethod
    def to_create_version_command(
        request: CreatePromptVersionRequest, author: str | None
    ) -> CreatePromptVersionCommand:
        return CreatePromptVersionCommand(
            messages=_messages_from_api(request.messages),
            origin=_origin(request.origin),
            notes=request.notes,
            author=author,
        )

    @staticmethod
    def to_list_prompts_query(
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        name: str | None,
    ) -> ListPromptsQuery:
        return ListPromptsQuery(
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=PromptSortBy(enum_value(sort_by or PromptSortBy.UPDATED_AT)),
            order=sort_order(order),
            name=name,
        )

    @staticmethod
    def to_list_versions_query(
        prompt_id: UUID, offset: int | None, limit: int | None, order: str | Enum | None
    ) -> ListPromptVersionsQuery:
        return ListPromptVersionsQuery(
            prompt_id=prompt_id,
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            order=sort_order(order),
        )

    @staticmethod
    def to_prompt(prompt: Prompt) -> ApiPrompt:
        return ApiPrompt.from_dict(
            {
                "id": str(prompt.identifier),
                "name": prompt.name,
                "description": prompt.description,
                "latestVersion": prompt.latest_version,
                "createdAt": prompt.created_at.isoformat(),
                "updatedAt": prompt.updated_at.isoformat(),
            }
        )

    @staticmethod
    def to_prompt_version(version: PromptVersion) -> ApiPromptVersion:
        return ApiPromptVersion.from_dict(
            {
                "promptId": str(version.prompt_id),
                "version": version.version,
                "messages": _messages_to_api(version.messages),
                "variables": list(version.variables),
                "origin": version.origin.value,
                "notes": version.notes,
                "author": version.author,
                "contentSha256": version.content_sha256,
                "createdAt": version.created_at.isoformat(),
            }
        )

    @staticmethod
    def to_prompt_page(page: PromptPage) -> PromptListResponse:
        return PromptListResponse(
            data=[PromptRestMapper.to_prompt(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def to_prompt_version_page(page: PromptVersionPage) -> PromptVersionListResponse:
        return PromptVersionListResponse(
            data=[PromptRestMapper.to_prompt_version(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def to_profile_prompts(prompts: ProfilePrompts) -> ApiProfilePrompts:
        return ApiProfilePrompts.from_dict(
            {
                "profile": prompts.profile,
                "status": prompts.status.value,
                "detail": prompts.detail,
                "prompts": [
                    {
                        "id": descriptor.identifier,
                        "version": descriptor.version,
                        "promptType": descriptor.prompt_type,
                        "environment": descriptor.environment,
                        "updatedAt": (
                            descriptor.updated_at.isoformat()
                            if descriptor.updated_at is not None
                            else None
                        ),
                    }
                    for descriptor in prompts.prompts
                ],
            }
        )

    @staticmethod
    def to_remote_prompt(prompt: RemotePrompt) -> ApiRemotePrompt:
        return ApiRemotePrompt.from_dict(
            {
                "profile": prompt.profile,
                "id": prompt.identifier,
                "version": prompt.version,
                "promptType": prompt.prompt_type,
                "template": prompt.template,
                "environments": list(prompt.environments),
            }
        )

    @staticmethod
    def to_prompt_ref(reference: ApiPromptRef) -> PromptRef:
        return PromptRef(
            source=PromptSource(enum_value(reference.source)),
            prompt_id=reference.prompt_id,
            version=reference.version,
        )

    @staticmethod
    def prompt_ref_to_api(reference: PromptRef) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "source": reference.source.value,
            "promptId": reference.prompt_id,
        }
        if reference.version is not None:
            payload["version"] = reference.version
        return payload

    @staticmethod
    def prompt_snapshot_to_api(snapshot: PromptSnapshot) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "source": snapshot.source.value,
            "promptId": snapshot.prompt_id,
            "name": snapshot.name,
            "version": snapshot.version,
            "template": snapshot.template,
            "variables": list(snapshot.variables),
            "contentSha256": snapshot.content_sha256,
            "resolvedAt": snapshot.resolved_at.isoformat(),
        }
        if snapshot.messages is not None:
            payload["messages"] = _messages_to_api(snapshot.messages)
        return payload


def _messages_from_api(messages: list[ApiPromptMessage]) -> tuple[PromptMessage, ...]:
    return tuple(
        PromptMessage(role=PromptRole(message.role), content=message.content)
        for message in messages
    )


def _messages_to_api(messages: tuple[PromptMessage, ...]) -> list[dict[str, str]]:
    return [{"role": message.role.value, "content": message.content} for message in messages]


def _origin(origin: str | Enum | None) -> PromptVersionOrigin:
    return PromptVersionOrigin(enum_value(origin or PromptVersionOrigin.MANUAL))

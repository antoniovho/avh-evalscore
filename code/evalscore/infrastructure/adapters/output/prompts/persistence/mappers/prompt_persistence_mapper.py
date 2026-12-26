from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_mapping_value,
    _as_string,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.dtos.prompt_dto import (
    PromptRecord,
    PromptVersionRecord,
)


def prompt_to_record(prompt: Prompt) -> PromptRecord:
    """Create a persistence DTO from prompt metadata."""
    return PromptRecord(
        id=prompt.identifier,
        name=prompt.name,
        description=prompt.description,
        latest_version=prompt.latest_version,
        created_at=prompt.created_at,
        updated_at=prompt.updated_at,
    )


def prompt_from_record(record: PromptRecord) -> Prompt:
    """Build prompt metadata from its persistence record."""
    return Prompt(
        identifier=record.id,
        name=record.name,
        description=record.description,
        latest_version=record.latest_version,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


def version_to_record(version: PromptVersion) -> PromptVersionRecord:
    """Create a persistence DTO from an immutable prompt version."""
    return PromptVersionRecord(
        prompt_id=version.prompt_id,
        version=version.version,
        messages=messages_to_payload(version.messages),
        origin=version.origin.value,
        notes=version.notes,
        author=version.author,
        content_sha256=version.content_sha256,
        created_at=version.created_at,
    )


def version_from_record(record: PromptVersionRecord) -> PromptVersion:
    """Build an immutable prompt version from its persistence record."""
    return PromptVersion(
        prompt_id=record.prompt_id,
        version=record.version,
        messages=messages_from_payload(record.messages),
        origin=PromptVersionOrigin(record.origin),
        created_at=record.created_at,
        notes=record.notes,
        author=record.author,
    )


def messages_to_payload(messages: tuple[PromptMessage, ...]) -> list[dict[str, str]]:
    """Serialize template messages as JSON objects."""
    return [{"role": message.role.value, "content": message.content} for message in messages]


def messages_from_payload(payload: list[object]) -> tuple[PromptMessage, ...]:
    """Deserialize template messages stored as JSON objects."""
    return tuple(
        PromptMessage(
            role=PromptRole(_as_string(item, "role")), content=_as_string(item, "content")
        )
        for item in (_as_mapping_value(message, "prompt_message") for message in payload)
    )

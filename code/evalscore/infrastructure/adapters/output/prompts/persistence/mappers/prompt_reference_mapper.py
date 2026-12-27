"""JSON payloads of prompt references in targets and prompt snapshots in runs."""

from collections.abc import Mapping
from datetime import datetime

from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSnapshot, PromptSource
from evalscore.infrastructure.adapters.output.commons.persistence.values import (
    _as_integer,
    _as_list,
    _as_optional_string,
    _as_string,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_persistence_mapper import (  # noqa: E501
    messages_from_payload,
    messages_to_payload,
)


def prompt_ref_to_payload(reference: PromptRef) -> dict[str, object]:
    """Serialize the prompt reference of a target."""
    return {
        "source": reference.source.value,
        "prompt_id": reference.prompt_id,
        "version": reference.version,
    }


def prompt_ref_from_payload(payload: Mapping[str, object]) -> PromptRef:
    """Deserialize the prompt reference of a target."""
    version = payload.get("version")
    return PromptRef(
        source=PromptSource(_as_string(payload, "source")),
        prompt_id=_as_string(payload, "prompt_id"),
        version=_as_integer(payload, "version") if version is not None else None,
    )


def prompt_snapshot_to_payload(snapshot: PromptSnapshot) -> dict[str, object]:
    """Serialize the prompt version pinned by a run."""
    return {
        "source": snapshot.source.value,
        "prompt_id": snapshot.prompt_id,
        "version": snapshot.version,
        "resolved_at": snapshot.resolved_at.isoformat(),
        "name": snapshot.name,
        "messages": (
            messages_to_payload(snapshot.messages) if snapshot.messages is not None else None
        ),
        "template": snapshot.template,
        "variables": list(snapshot.variables),
        "content_sha256": snapshot.content_sha256,
    }


def prompt_snapshot_from_payload(payload: Mapping[str, object]) -> PromptSnapshot:
    """Deserialize the prompt version pinned by a run."""
    messages = payload.get("messages")
    return PromptSnapshot(
        source=PromptSource(_as_string(payload, "source")),
        prompt_id=_as_string(payload, "prompt_id"),
        version=_as_integer(payload, "version"),
        resolved_at=datetime.fromisoformat(_as_string(payload, "resolved_at")),
        name=_as_optional_string(payload, "name"),
        messages=messages_from_payload(_as_list(payload, "messages")) if messages else None,
        template=_as_optional_string(payload, "template"),
        variables=tuple(str(name) for name in _as_list(payload, "variables")),
        content_sha256=_as_optional_string(payload, "content_sha256"),
    )

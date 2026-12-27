"""Logic-free ``{{variable}}`` templates shared by prompt versions and snapshots."""

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from evalscore.domain.model.exceptions.validation_error import ValidationError

MAX_PROMPT_MESSAGES = 50
MAX_PROMPT_MESSAGE_LENGTH = 50_000
MAX_TEMPLATE_VARIABLES = 100
_PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")


class PromptRole(StrEnum):
    """Roles a prompt template message may use."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class PromptMessage:
    """One template message whose content may contain ``{{variable}}`` placeholders."""

    role: PromptRole
    content: str

    def __post_init__(self) -> None:
        if not self.content.strip():
            raise ValidationError("prompt message content cannot be empty")
        if len(self.content) > MAX_PROMPT_MESSAGE_LENGTH:
            raise ValidationError(
                f"prompt message content cannot exceed {MAX_PROMPT_MESSAGE_LENGTH} characters"
            )


def validate_messages(messages: tuple[PromptMessage, ...]) -> None:
    """Check the size limits of a template and of its variables."""
    if not 1 <= len(messages) <= MAX_PROMPT_MESSAGES:
        raise ValidationError(f"a prompt requires between 1 and {MAX_PROMPT_MESSAGES} messages")
    if len(template_variables(messages)) > MAX_TEMPLATE_VARIABLES:
        raise ValidationError(f"a prompt cannot use more than {MAX_TEMPLATE_VARIABLES} variables")


def template_variables(messages: Iterable[PromptMessage]) -> tuple[str, ...]:
    """Return the distinct placeholders in order of first appearance."""
    return text_variables(message.content for message in messages)


def text_variables(texts: Iterable[str]) -> tuple[str, ...]:
    """Return the distinct placeholders of raw template texts in order of appearance."""
    names: dict[str, None] = {}
    for text in texts:
        for match in _PLACEHOLDER.finditer(text):
            names.setdefault(match.group(1), None)
    return tuple(names)


def render_messages(
    messages: Iterable[PromptMessage], variables: Mapping[str, object]
) -> tuple[PromptMessage, ...]:
    """Replace every placeholder with its variable; values that are not strings become JSON."""
    rendered = []
    for message in messages:
        missing = [name for name in text_variables((message.content,)) if name not in variables]
        if missing:
            raise ValidationError(f"prompt variables are missing: {', '.join(missing)}")
        content = _PLACEHOLDER.sub(
            lambda match: _render_value(variables[match.group(1)]), message.content
        )
        rendered.append(PromptMessage(role=message.role, content=content))
    return tuple(rendered)


def messages_sha256(messages: Iterable[PromptMessage]) -> str:
    """Hash the canonical JSON of template messages."""
    canonical = json.dumps(
        [{"role": message.role.value, "content": message.content} for message in messages],
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return text_sha256(canonical)


def text_sha256(text: str) -> str:
    """Hash a UTF-8 text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _render_value(value: object) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, sort_keys=True)

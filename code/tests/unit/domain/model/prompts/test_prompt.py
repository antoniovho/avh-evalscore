from datetime import UTC, datetime
from uuid import UUID

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_template import (
    PromptMessage,
    PromptRole,
    messages_sha256,
)

PROMPT_ID = UUID("00000000-0000-0000-0000-0000000000a1")
CREATED_AT = datetime(2026, 5, 2, tzinfo=UTC)
LATER = datetime(2026, 5, 3, tzinfo=UTC)
MESSAGES = (PromptMessage(role=PromptRole.SYSTEM, content="Help {{customerName}}."),)


class TestPrompt:
    def test_when_versions_are_added_expect_consecutive_numbers_and_latest_updated(self) -> None:
        prompt = _a_prompt()

        first = prompt.add_version(MESSAGES, PromptVersionOrigin.MANUAL, CREATED_AT)
        second = prompt.add_version(
            MESSAGES, PromptVersionOrigin.OPTIMIZER, LATER, notes="tuned", author="ana"
        )

        assert (first.version, second.version) == (1, 2)
        assert prompt.latest_version == 2
        assert prompt.updated_at == LATER
        assert second.prompt_id == PROMPT_ID
        assert (second.origin, second.notes, second.author) == (
            PromptVersionOrigin.OPTIMIZER,
            "tuned",
            "ana",
        )

    def test_when_renamed_expect_metadata_replaced(self) -> None:
        prompt = _a_prompt()

        prompt.rename("billing-agent", "Billing", LATER)

        assert (prompt.name, prompt.description, prompt.updated_at) == (
            "billing-agent",
            "Billing",
            LATER,
        )

    @pytest.mark.parametrize(
        ("name", "message"), [(" ", "cannot be empty"), ("x" * 256, "cannot exceed 255")]
    )
    def test_when_name_is_invalid_expect_validation_error(self, name, message) -> None:
        with pytest.raises(ValidationError, match=message):
            _a_prompt(name=name)


class TestPromptVersion:
    def test_when_created_expect_variables_and_content_hash_derived(self) -> None:
        version = PromptVersion(PROMPT_ID, 1, MESSAGES, PromptVersionOrigin.MANUAL, CREATED_AT)

        assert version.variables == ("customerName",)
        assert version.content_sha256 == messages_sha256(MESSAGES)

    def test_when_version_is_not_positive_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="must be positive"):
            PromptVersion(PROMPT_ID, 0, MESSAGES, PromptVersionOrigin.MANUAL, CREATED_AT)

    def test_when_author_is_too_long_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="author cannot exceed 255"):
            PromptVersion(
                PROMPT_ID, 1, MESSAGES, PromptVersionOrigin.MANUAL, CREATED_AT, author="a" * 256
            )


def _a_prompt(name: str = "support-agent") -> Prompt:
    return Prompt(
        identifier=PROMPT_ID,
        name=name,
        description=None,
        latest_version=0,
        created_at=CREATED_AT,
        updated_at=CREATED_AT,
    )

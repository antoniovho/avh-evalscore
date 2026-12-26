from datetime import UTC, datetime

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_reference import (
    PromptRef,
    PromptSnapshot,
    PromptSource,
    is_valid_prompt_identifier,
)
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole

PROMPT_UUID = "3fa85f64-5717-4562-b3fc-2c963f66afa6"
RESOLVED_AT = datetime(2026, 5, 2, tzinfo=UTC)
MESSAGES = (PromptMessage(role=PromptRole.SYSTEM, content="Help {{customerName}}."),)


class TestPromptRef:
    @pytest.mark.parametrize(
        ("source", "prompt_id", "version", "message"),
        [
            (PromptSource.LOCAL, "support-agent", None, "requires a prompt UUID"),
            (PromptSource.LITELLM, "support-agent.v2", None, "not in promptId"),
            (PromptSource.LITELLM, "-bad", None, "promptId is invalid"),
            (PromptSource.LITELLM, "support-agent", 0, "must be positive"),
        ],
        ids=["local-not-uuid", "litellm-suffix", "bad-id", "zero-version"],
    )
    def test_when_reference_is_invalid_expect_validation_error(
        self, source, prompt_id, version, message
    ) -> None:
        with pytest.raises(ValidationError, match=message):
            PromptRef(source=source, prompt_id=prompt_id, version=version)

    def test_when_pinned_expect_same_reference_with_version(self) -> None:
        reference = PromptRef(source=PromptSource.LOCAL, prompt_id=PROMPT_UUID)

        pinned = reference.pinned(3)

        assert pinned == PromptRef(source=PromptSource.LOCAL, prompt_id=PROMPT_UUID, version=3)

    @pytest.mark.parametrize(
        ("prompt_id", "expected"),
        [("support-agent.v2", True), ("ns:agent_1", True), ("-x", False), ("a b", False)],
    )
    def test_when_identifier_is_checked_expect_pattern_applied(self, prompt_id, expected) -> None:
        assert is_valid_prompt_identifier(prompt_id) is expected


class TestPromptSnapshot:
    def test_when_local_snapshot_has_no_messages_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="requires its messages"):
            PromptSnapshot(PromptSource.LOCAL, PROMPT_UUID, 1, RESOLVED_AT)

    def test_when_local_snapshot_is_rendered_expect_variables_replaced(self) -> None:
        snapshot = _a_local_snapshot()

        rendered = snapshot.render({"customerName": "Ana"})

        assert rendered == (PromptMessage(role=PromptRole.SYSTEM, content="Help Ana."),)

    def test_when_litellm_snapshot_is_rendered_expect_validation_error(self) -> None:
        snapshot = PromptSnapshot(PromptSource.LITELLM, "support-agent", 2, RESOLVED_AT)

        with pytest.raises(ValidationError, match="only LOCAL"):
            snapshot.render({})

    def test_when_case_lacks_variables_expect_only_local_snapshots_report_them(self) -> None:
        remote = PromptSnapshot(
            PromptSource.LITELLM, "support-agent", 2, RESOLVED_AT, variables=("customerName",)
        )

        assert _a_local_snapshot().missing_variables({}) == ("customerName",)
        assert remote.missing_variables({}) == ()

    def test_when_template_exceeds_limit_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot exceed 200000"):
            PromptSnapshot(
                PromptSource.LITELLM, "support-agent", 1, RESOLVED_AT, template="x" * 200_001
            )


def _a_local_snapshot() -> PromptSnapshot:
    return PromptSnapshot(
        PromptSource.LOCAL,
        PROMPT_UUID,
        1,
        RESOLVED_AT,
        messages=MESSAGES,
        variables=("customerName",),
    )

import pytest

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.prompts.prompt_template import (
    PromptMessage,
    PromptRole,
    messages_sha256,
    render_messages,
    template_variables,
    validate_messages,
)


class TestPromptMessage:
    def test_when_content_is_blank_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot be empty"):
            PromptMessage(role=PromptRole.SYSTEM, content="  ")

    def test_when_content_exceeds_limit_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="cannot exceed 50000"):
            PromptMessage(role=PromptRole.SYSTEM, content="x" * 50_001)


class TestTemplateVariables:
    def test_when_placeholders_repeat_expect_distinct_names_in_order(self) -> None:
        messages = (
            PromptMessage(role=PromptRole.SYSTEM, content="Hi {{ name }}, about {{topic}}."),
            PromptMessage(role=PromptRole.USER, content="{{topic}} for {{name}} {{ 1bad }}"),
        )

        variables = template_variables(messages)

        assert variables == ("name", "topic")

    def test_when_template_has_too_many_variables_expect_validation_error(self) -> None:
        content = " ".join(f"{{{{v{index}}}}}" for index in range(101))

        with pytest.raises(ValidationError, match="more than 100 variables"):
            validate_messages((PromptMessage(role=PromptRole.USER, content=content),))

    @pytest.mark.parametrize("count", [0, 51])
    def test_when_message_count_is_out_of_range_expect_validation_error(self, count) -> None:
        messages = tuple(PromptMessage(role=PromptRole.USER, content="x") for _ in range(count))

        with pytest.raises(ValidationError, match="between 1 and 50 messages"):
            validate_messages(messages)


class TestRenderMessages:
    def test_when_variables_are_given_expect_strings_inline_and_others_as_json(self) -> None:
        messages = (PromptMessage(role=PromptRole.SYSTEM, content="{{name}}: {{order}}"),)

        rendered = render_messages(messages, {"name": "Ana", "order": {"b": 2, "a": 1}})

        assert rendered == (PromptMessage(role=PromptRole.SYSTEM, content='Ana: {"a": 1, "b": 2}'),)

    def test_when_variable_is_missing_expect_validation_error_naming_it(self) -> None:
        messages = (PromptMessage(role=PromptRole.SYSTEM, content="{{name}} {{city}}"),)

        with pytest.raises(ValidationError, match="missing: city"):
            render_messages(messages, {"name": "Ana"})


class TestMessagesSha256:
    def test_when_content_changes_expect_different_hash(self) -> None:
        first = (PromptMessage(role=PromptRole.SYSTEM, content="a"),)
        second = (PromptMessage(role=PromptRole.SYSTEM, content="b"),)

        assert messages_sha256(first) == messages_sha256(first)
        assert messages_sha256(first) != messages_sha256(second)
        assert len(messages_sha256(first)) == 64

import pytest

from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class TestEntityNotFoundError:
    @pytest.mark.parametrize(
        ("scope", "expected_message"),
        [
            (None, "evaluation case 'case-123' was not found"),
            (
                "evaluation 'evaluation-456'",
                "evaluation case 'case-123' was not found in evaluation 'evaluation-456'.",
            ),
            ("", "evaluation case 'case-123' was not found in ."),
        ],
        ids=["without-scope", "with-scope", "explicit-empty-scope"],
    )
    def test_when_entity_is_missing_expect_contextual_message_and_user_classification(
        self, scope: str | None, expected_message: str
    ) -> None:
        error = EntityNotFoundError("evaluation case", "case-123", scope=scope)

        assert str(error) == expected_message
        assert error.args == (expected_message,)
        assert error.error_description == expected_message
        assert error.code == "ENTITY_NOT_FOUND"
        assert error.origin is ErrorOrigin.USER
        assert error.provider_name is None

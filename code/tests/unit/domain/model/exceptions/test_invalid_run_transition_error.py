import pytest

from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError


class TestInvalidRunTransitionError:
    @pytest.mark.parametrize(
        ("current_status", "target_status", "expected_message"),
        [
            ("COMPLETED", "RUNNING", "cannot transition from COMPLETED to RUNNING"),
            ("FAILED", "CANCELLED", "cannot transition from FAILED to CANCELLED"),
        ],
        ids=["restart-completed-run", "cancel-failed-run"],
    )
    def test_when_transition_is_invalid_expect_contextual_message_and_user_classification(
        self, current_status: str, target_status: str, expected_message: str
    ) -> None:
        error = InvalidRunTransitionError(current_status, target_status)

        assert str(error) == expected_message
        assert error.args == (expected_message,)
        assert error.error_description == expected_message
        assert error.code == "INVALID_RUN_TRANSITION"
        assert error.origin is ErrorOrigin.USER
        assert error.provider_name is None

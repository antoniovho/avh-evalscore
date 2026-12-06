from collections.abc import Callable

import pytest

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError


class TestDomainException:
    @pytest.mark.parametrize(
        ("description", "expected_message", "provider_name"),
        [
            (None, "Entity not found", None),
            ("evaluation was not found", "evaluation was not found", None),
            ("", "", None),
            ("provider invocation failed", "provider invocation failed", "LITELLM"),
        ],
        ids=[
            "catalog-description",
            "custom-description",
            "explicit-empty-description",
            "provider-context",
        ],
    )
    def test_when_context_is_supplied_expect_metadata_separate_from_message_and_exception_args(
        self, description: str | None, expected_message: str, provider_name: str | None
    ) -> None:
        error = DomainException(
            error=DomainError.ENTITY_NOT_FOUND,
            origin=ErrorOrigin.INTERNAL,
            error_description=description,
            provider_name=provider_name,
        )

        assert str(error) == expected_message
        assert error.args == (expected_message,)
        assert error.error_description == expected_message
        assert error.code == "ENTITY_NOT_FOUND"
        assert error.origin is ErrorOrigin.INTERNAL
        assert error.provider_name == provider_name


class TestConcreteDomainErrors:
    @pytest.mark.parametrize(
        ("exception_factory", "code", "origin", "message"),
        [
            (
                ValidationError,
                "VALIDATION_ERROR",
                ErrorOrigin.USER,
                "A value violates a domain invariant",
            ),
            (
                EvaluationConfigurationUnavailableError,
                "EVALUATION_CONFIGURATION_UNAVAILABLE",
                ErrorOrigin.PROVIDER,
                "Evaluation configuration is unavailable",
            ),
        ],
        ids=["validation", "provider-availability"],
    )
    def test_when_failure_has_no_description_expect_catalog_classification_and_default_message(
        self,
        exception_factory: Callable[[], DomainException],
        code: str,
        origin: ErrorOrigin,
        message: str,
    ) -> None:
        error = exception_factory()

        assert isinstance(error, DomainException)
        assert error.code == code
        assert error.origin is origin
        assert str(error) == message
        assert error.error_description == message
        assert error.provider_name is None

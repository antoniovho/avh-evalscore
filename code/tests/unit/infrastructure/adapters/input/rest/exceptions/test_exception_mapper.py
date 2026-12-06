import json
from uuid import UUID

import pytest
from fastapi import Request

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper import ExceptionMapper


class TestExceptionMapper:
    @pytest.mark.parametrize(
        ("error", "status"),
        [
            (ValidationError("invalid configuration"), 422),
            (EntityNotFoundError("evaluation", "missing"), 404),
            (InvalidRunTransitionError("COMPLETED", "RUNNING"), 409),
            (EvaluationConfigurationUnavailableError("model is not available"), 502),
        ],
        ids=["invalid-domain-value", "missing-resource", "invalid-run-transition", "availability"],
    )
    def test_when_domain_error_is_mapped_expect_safe_problem_details(
        self, error: DomainException, status: int
    ) -> None:
        response = ExceptionMapper.domain_to_problem_response(Request({"type": "http"}), error)

        assert response.status_code == status
        assert response.media_type == "application/problem+json"
        body = json.loads(bytes(response.body))
        assert body["type"] == f"/problems/{error.code.lower().replace('_', '-')}"
        assert body["title"]
        assert body["status"] == status
        assert UUID(body["instance"].removeprefix("urn:uuid:"))
        if isinstance(error, EvaluationConfigurationUnavailableError):
            assert body["detail"] == "A dependent service error occurred."
        else:
            assert body["detail"] == str(error)

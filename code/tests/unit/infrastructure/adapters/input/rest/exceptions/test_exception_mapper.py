import json
from uuid import UUID

import pytest
from fastapi import Request

from evalscore.domain.model.exceptions.case_import_errors import (
    CaseImportLimitExceededError,
    CaseImportRecordError,
    InvalidCaseImportError,
    MalformedCaseImportError,
)
from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.evaluation_run_not_completed_error import (
    EvaluationRunNotCompletedError,
)
from evalscore.domain.model.exceptions.experiment_not_finished_error import (
    ExperimentNotFinishedError,
)
from evalscore.domain.model.exceptions.invalid_evaluation_trace_error import (
    InvalidEvaluationTraceError,
)
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError
from evalscore.domain.model.exceptions.judge_required_error import JudgeRequiredError
from evalscore.domain.model.exceptions.prompt_name_conflict_error import PromptNameConflictError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper import ExceptionMapper

INVALID_LINE = CaseImportRecordError(2, "The line is not valid JSON.")


class TestExceptionMapper:
    @pytest.mark.parametrize(
        ("error", "status"),
        [
            (EvaluationRunNotCompletedError("run", "RUNNING"), 409),
            (ExperimentNotFinishedError("experiment"), 409),
            (ValidationError("invalid configuration"), 422),
            (EntityNotFoundError("evaluation", "missing"), 404),
            (InvalidRunTransitionError("COMPLETED", "RUNNING"), 409),
            (EvaluationConfigurationUnavailableError("model is not available"), 502),
            (JudgeRequiredError(("accuracy",)), 422),
            (InvalidEvaluationTraceError("trace step cost cannot be negative"), 500),
            (PromptNameConflictError("support-agent"), 409),
        ],
        ids=[
            "run-not-completed",
            "experiment-not-finished",
            "invalid-domain-value",
            "missing-resource",
            "invalid-run-transition",
            "availability",
            "judge-required",
            "internal-invariant",
            "prompt-name-conflict",
        ],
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
        elif isinstance(error, InvalidEvaluationTraceError):
            assert body["detail"] == "An unexpected server error occurred."
        else:
            assert body["detail"] == str(error)

    @pytest.mark.parametrize(
        ("error", "status", "problem_type", "title"),
        [
            (
                MalformedCaseImportError(
                    (CaseImportRecordError(2, "The line is not valid JSON."),)
                ),
                400,
                "/problems/invalid-jsonl",
                "Invalid JSONL document",
            ),
            (
                InvalidCaseImportError((INVALID_LINE,)),
                422,
                "/problems/invalid-evaluation-case",
                "Invalid evaluation case",
            ),
        ],
        ids=["malformed", "invalid"],
    )
    def test_when_import_records_fail_expect_problem_with_invalid_records(
        self, error: DomainException, status: int, problem_type: str, title: str
    ) -> None:
        response = ExceptionMapper.domain_to_problem_response(Request({"type": "http"}), error)

        body = json.loads(bytes(response.body))
        assert response.status_code == status
        assert response.media_type == "application/problem+json"
        assert body["type"] == problem_type
        assert body["title"] == title
        assert body["invalidRecords"] == [
            {"lineNumber": 2, "detail": "The line is not valid JSON."}
        ]

    @pytest.mark.parametrize(("line_number", "has_line"), [(1002, True), (None, False)])
    def test_when_import_exceeds_limit_expect_payload_too_large_problem(
        self, line_number: int | None, has_line: bool
    ) -> None:
        error = CaseImportLimitExceededError("too large", line_number=line_number)

        response = ExceptionMapper.domain_to_problem_response(Request({"type": "http"}), error)

        body = json.loads(bytes(response.body))
        assert response.status_code == 413
        assert body["type"] == "/problems/payload-too-large"
        assert body["title"] == "Payload Too Large"
        assert body["detail"] == "too large"
        assert ("lineNumber" in body) is has_line
        assert body.get("lineNumber") == line_number

    @pytest.mark.parametrize(
        ("status", "problem_type"),
        [(415, "/problems/unsupported-media-type"), (404, "about:blank")],
    )
    def test_when_framework_http_error_is_mapped_expect_problem_details(
        self, status: int, problem_type: str
    ) -> None:
        response = ExceptionMapper.http_to_problem_response(Request({"type": "http"}), status)

        body = json.loads(bytes(response.body))
        assert response.status_code == status
        assert response.media_type == "application/problem+json"
        assert body["status"] == status
        assert body["type"] == problem_type

    def test_when_framework_status_is_not_standard_expect_generic_problem(self) -> None:
        response = ExceptionMapper.http_to_problem_response(Request({"type": "http"}), 499)

        body = json.loads(bytes(response.body))
        assert response.status_code == 499
        assert (body["title"], body["detail"]) == ("HTTP error", "The request failed.")

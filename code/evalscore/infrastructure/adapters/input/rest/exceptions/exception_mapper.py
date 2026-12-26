"""Map REST failures to client-safe RFC 7807 responses."""

from collections.abc import Mapping
from http import HTTPStatus
from uuid import uuid4

from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_case_import_limit_problem import (
    EvaluationCaseImportLimitProblem,
)
from avh_evalscore_server.models.evaluation_case_import_problem import (
    EvaluationCaseImportProblem,
)
from avh_evalscore_server.models.evaluation_case_import_problem_all_of_invalid_records import (
    EvaluationCaseImportProblemAllOfInvalidRecords,
)
from fastapi import Request
from fastapi.responses import JSONResponse

from evalscore.domain.model.exceptions.case_import_errors import (
    CaseImportLimitExceededError,
    InvalidCaseImportError,
    MalformedCaseImportError,
)
from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from evalscore.domain.model.exceptions.evaluation_run_not_completed_error import (
    EvaluationRunNotCompletedError,
)
from evalscore.domain.model.exceptions.experiment_not_finished_error import (
    ExperimentNotFinishedError,
)
from evalscore.domain.model.exceptions.invalid_run_transition_error import InvalidRunTransitionError
from evalscore.domain.model.exceptions.judge_required_error import JudgeRequiredError
from evalscore.domain.model.exceptions.prompt_name_conflict_error import PromptNameConflictError
from evalscore.domain.model.exceptions.validation_error import ValidationError

_GENERIC_SERVER_ERROR_DETAIL = "An unexpected server error occurred."
_GENERIC_PROVIDER_ERROR_DETAIL = "A dependent service error occurred."

_EXCEPTION_STATUS_MAP: dict[type[DomainException], HTTPStatus] = {
    EntityNotFoundError: HTTPStatus.NOT_FOUND,
    InvalidRunTransitionError: HTTPStatus.CONFLICT,
    PromptNameConflictError: HTTPStatus.CONFLICT,
    ExperimentNotFinishedError: HTTPStatus.CONFLICT,
    EvaluationRunNotCompletedError: HTTPStatus.CONFLICT,
    ValidationError: HTTPStatus.UNPROCESSABLE_ENTITY,
    JudgeRequiredError: HTTPStatus.UNPROCESSABLE_ENTITY,
    EvaluationConfigurationUnavailableError: HTTPStatus.BAD_GATEWAY,
    MalformedCaseImportError: HTTPStatus.BAD_REQUEST,
    InvalidCaseImportError: HTTPStatus.UNPROCESSABLE_ENTITY,
    CaseImportLimitExceededError: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
}

_ORIGIN_STATUS_MAP: dict[ErrorOrigin, HTTPStatus] = {
    ErrorOrigin.USER: HTTPStatus.UNPROCESSABLE_ENTITY,
    ErrorOrigin.INTERNAL: HTTPStatus.INTERNAL_SERVER_ERROR,
    ErrorOrigin.PROVIDER: HTTPStatus.BAD_GATEWAY,
}


def problem_instance(request: Request) -> str:
    """Return an opaque identifier shared by the response and server logs."""
    instance = getattr(request.state, "problem_instance", None)
    if instance is None:
        instance = f"urn:uuid:{uuid4()}"
        request.state.problem_instance = instance
    return instance


def build_problem_response(
    request: Request,
    http_status: int,
    title: str,
    detail: str,
    problem_type: str = "about:blank",
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build a contract-compliant RFC 7807 response."""
    error_details = ErrorDetails(
        type=problem_type,
        status=http_status,
        title=title,
        detail=detail,
        instance=problem_instance(request),
    )
    return JSONResponse(
        status_code=http_status,
        content=error_details.model_dump(by_alias=True),
        media_type="application/problem+json",
        headers=headers,
    )


def _problem_json(
    http_status: int,
    problem: ErrorDetails | EvaluationCaseImportProblem | EvaluationCaseImportLimitProblem,
) -> JSONResponse:
    return JSONResponse(
        status_code=http_status,
        content=problem.model_dump(by_alias=True, exclude_none=True),
        media_type="application/problem+json",
    )


class ExceptionMapper:
    """Map expected domain failures to client-safe problem responses."""

    @staticmethod
    def domain_to_problem_response(request: Request, error: DomainException) -> JSONResponse:
        """Map an expected domain failure to its HTTP problem response."""
        status = _EXCEPTION_STATUS_MAP.get(type(error), _ORIGIN_STATUS_MAP[error.origin])
        problem_type = f"/problems/{error.code.lower().replace('_', '-')}"
        if isinstance(error, (MalformedCaseImportError, InvalidCaseImportError)):
            return _problem_json(
                status,
                EvaluationCaseImportProblem(
                    type=problem_type,
                    status=status,
                    title=DomainError[error.code].message,
                    detail=error.error_description,
                    instance=problem_instance(request),
                    invalidRecords=[
                        EvaluationCaseImportProblemAllOfInvalidRecords(
                            lineNumber=record.line_number, detail=record.detail
                        )
                        for record in error.invalid_records
                    ],
                ),
            )
        if isinstance(error, CaseImportLimitExceededError):
            return _problem_json(
                status,
                EvaluationCaseImportLimitProblem(
                    type=problem_type,
                    status=status,
                    title=DomainError[error.code].message,
                    detail=error.error_description,
                    instance=problem_instance(request),
                    lineNumber=error.line_number,
                ),
            )
        return build_problem_response(
            request,
            status,
            status.phrase,
            ExceptionMapper._safe_detail(error),
            problem_type=problem_type,
        )

    @staticmethod
    def http_to_problem_response(
        request: Request, http_status: int, headers: Mapping[str, str] | None = None
    ) -> JSONResponse:
        """Map framework HTTP errors (unknown route, wrong media type, ...) to problems.

        Framework headers such as ``Allow`` on 405 responses are preserved.
        """
        if http_status == HTTPStatus.UNSUPPORTED_MEDIA_TYPE:
            return build_problem_response(
                request,
                http_status,
                HTTPStatus.UNSUPPORTED_MEDIA_TYPE.phrase,
                "Use application/x-ndjson for JSONL imports.",
                problem_type="/problems/unsupported-media-type",
                headers=headers,
            )
        try:
            status = HTTPStatus(http_status)
        except ValueError:
            return build_problem_response(
                request, http_status, "HTTP error", "The request failed.", headers=headers
            )
        return build_problem_response(
            request, http_status, status.phrase, status.description, headers=headers
        )

    @staticmethod
    def request_validation_to_problem_response(request: Request) -> JSONResponse:
        """Map request validation failures without reflecting input values."""
        status = HTTPStatus.UNPROCESSABLE_ENTITY
        return build_problem_response(
            request,
            status,
            status.phrase,
            "The request body or parameters are invalid.",
            problem_type="/problems/request-validation",
        )

    @staticmethod
    def _safe_detail(error: DomainException) -> str:
        """Avoid exposing provider or internal failure details to clients."""
        if error.origin is ErrorOrigin.USER:
            return error.error_description
        if error.origin is ErrorOrigin.PROVIDER:
            return _GENERIC_PROVIDER_ERROR_DETAIL
        return _GENERIC_SERVER_ERROR_DETAIL

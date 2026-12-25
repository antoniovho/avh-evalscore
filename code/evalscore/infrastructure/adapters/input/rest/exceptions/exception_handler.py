"""FastAPI handlers for expected and unexpected REST failures."""

import logging
from types import TracebackType

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper import (
    ExceptionMapper,
    build_problem_response,
    problem_instance,
)

logger = logging.getLogger(__name__)
_GENERIC_SERVER_ERROR_DETAIL = "An unexpected server error occurred."


def _raise_location(error: BaseException) -> str:
    """Return the module and line that raised an exception for log correlation."""
    traceback: TracebackType | None = error.__traceback__
    if traceback is None:
        return type(error).__module__
    while traceback.tb_next is not None:
        traceback = traceback.tb_next
    module = traceback.tb_frame.f_globals.get("__name__", "unknown")
    return f"{module}:{traceback.tb_lineno}"


class ExceptionHandler:
    """Handle REST failures through an injected domain exception mapper."""

    def __init__(self, exception_mapper: ExceptionMapper) -> None:
        self._exception_mapper = exception_mapper

    def domain_exception_handler(self, request: Request, error: Exception) -> JSONResponse:
        """Translate an expected domain failure into a safe problem response."""
        assert isinstance(error, DomainException)
        logger.info(
            "[%s][%s][%s] %s | raised at %s",
            problem_instance(request),
            error.code,
            error.origin.value,
            error.error_description,
            _raise_location(error),
        )
        return self._exception_mapper.domain_to_problem_response(request, error)

    def request_validation_exception_handler(
        self, request: Request, error: Exception
    ) -> JSONResponse:
        """Return a safe problem response for malformed client input."""
        assert isinstance(error, RequestValidationError)
        logger.info(
            "[%s][REQUEST_VALIDATION] %d validation error(s)",
            problem_instance(request),
            len(error.errors()),
        )
        return self._exception_mapper.request_validation_to_problem_response(request)

    def http_exception_handler(self, request: Request, error: Exception) -> JSONResponse:
        """Return framework HTTP errors as problem details instead of plain JSON."""
        assert isinstance(error, StarletteHTTPException)
        logger.info("[%s][HTTP_%d]", problem_instance(request), error.status_code)
        return self._exception_mapper.http_to_problem_response(
            request, error.status_code, error.headers
        )

    def unexpected_exception_handler(self, request: Request, error: Exception) -> JSONResponse:
        """Translate unknown exceptions without exposing implementation details."""
        logger.error("Unhandled exception raised at %s", _raise_location(error), exc_info=error)
        return build_problem_response(
            request,
            http_status=500,
            title="Internal Server Error",
            detail=_GENERIC_SERVER_ERROR_DETAIL,
        )


def register_exception_handlers(
    application: FastAPI, exception_handler: ExceptionHandler | None = None
) -> None:
    """Register REST handlers for domain, validation, and unexpected failures."""
    handler = exception_handler or ExceptionHandler(ExceptionMapper())
    application.add_exception_handler(DomainException, handler.domain_exception_handler)
    application.add_exception_handler(
        RequestValidationError, handler.request_validation_exception_handler
    )
    application.add_exception_handler(StarletteHTTPException, handler.http_exception_handler)
    application.add_exception_handler(Exception, handler.unexpected_exception_handler)

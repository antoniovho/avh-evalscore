import json
from uuid import UUID

import pytest
from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_handler import (
    ExceptionHandler,
    register_exception_handlers,
)
from evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper import ExceptionMapper


class TestExceptionHandler:
    @pytest.fixture
    def exception_handler(self) -> ExceptionHandler:
        return ExceptionHandler(ExceptionMapper())

    def test_when_request_validation_fails_expect_problem_without_raw_input(
        self, exception_handler: ExceptionHandler
    ) -> None:
        request = Request({"type": "http"})
        error = RequestValidationError(
            [{"type": "value_error", "loc": ("body",), "input": "sensitive-test-input"}]
        )

        response = exception_handler.request_validation_exception_handler(request, error)

        assert response.status_code == 422
        assert response.media_type == "application/problem+json"
        body = json.loads(bytes(response.body))
        assert body["type"] == "/problems/request-validation"
        assert body["title"] == "Unprocessable Entity"
        assert body["status"] == 422
        assert body["detail"] == "The request body or parameters are invalid."
        assert UUID(body["instance"].removeprefix("urn:uuid:"))
        assert b"sensitive-test-input" not in response.body

    def test_when_method_is_not_allowed_expect_problem_keeping_allow_header(self) -> None:
        application = FastAPI()
        register_exception_handlers(application)

        @application.get("/evaluations")
        async def get() -> None:
            return None

        response = TestClient(application).post("/evaluations")

        assert response.status_code == 405
        assert response.headers["content-type"] == "application/problem+json"
        assert response.headers["allow"] == "GET"
        assert response.json()["title"] == "Method Not Allowed"

    @pytest.mark.parametrize("use_custom_handler", [False, True], ids=["default", "injected"])
    def test_when_registered_domain_failure_occurs_expect_mapped_http_response(
        self, exception_handler: ExceptionHandler, use_custom_handler: bool
    ) -> None:
        application = FastAPI()
        register_exception_handlers(application, exception_handler if use_custom_handler else None)

        @application.get("/evaluations/missing")
        async def get() -> None:
            raise EntityNotFoundError("evaluation", "missing")

        client = TestClient(application, raise_server_exceptions=False)
        response = client.get("/evaluations/missing")

        assert response.status_code == 404
        assert response.headers["content-type"] == "application/problem+json"
        body = response.json()
        assert body["type"] == "/problems/entity-not-found"
        assert body["title"] == "Not Found"
        assert body["status"] == 404
        assert body["detail"] == "evaluation 'missing' was not found"
        assert UUID(body["instance"].removeprefix("urn:uuid:"))

    def test_when_registered_request_validation_fails_expect_safe_http_problem(self) -> None:
        application = FastAPI()
        register_exception_handlers(application)

        @application.post("/validated")
        async def validate(count: int = Body(...)) -> None:  # noqa: B008
            return None

        client = TestClient(application, raise_server_exceptions=False)
        response = client.post("/validated", json="sensitive-test-input")

        assert response.status_code == 422
        body = response.json()
        assert body["type"] == "/problems/request-validation"
        assert body["title"] == "Unprocessable Entity"
        assert body["status"] == 422
        assert body["detail"] == "The request body or parameters are invalid."
        assert UUID(body["instance"].removeprefix("urn:uuid:"))
        assert "sensitive-test-input" not in response.text

    def test_when_unexpected_failure_occurs_expect_safe_internal_problem(
        self, exception_handler: ExceptionHandler
    ) -> None:
        application = FastAPI()
        register_exception_handlers(application, exception_handler)

        @application.get("/unexpected")
        async def unexpected() -> None:
            raise RuntimeError("sensitive failure")

        client = TestClient(application, raise_server_exceptions=False)
        response = client.get("/unexpected")

        assert response.status_code == 500
        assert response.headers["content-type"] == "application/problem+json"
        assert response.json()["detail"] == "An unexpected server error occurred."
        assert "sensitive failure" not in response.text

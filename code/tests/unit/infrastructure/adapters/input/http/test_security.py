from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

import pytest

from evalscore.config import AuthSettings
from evalscore.infrastructure.adapters.input.http.security import (
    AuthenticationError,
    JwtAuthenticationMiddleware,
    JwtAuthenticator,
    MockJwtAuthenticator,
    create_authenticator,
)


class TestJwtAuthenticator:
    def test_when_authorization_header_is_missing_expect_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="missing authorization"):
            JwtAuthenticator._extract_bearer_token(None)

    def test_when_authorization_scheme_is_not_bearer_expect_authentication_error(self) -> None:
        with pytest.raises(AuthenticationError, match="invalid authorization"):
            JwtAuthenticator._extract_bearer_token("Basic credentials")

    async def test_when_local_mock_is_enabled_expect_fixed_authenticated_subject(self) -> None:
        principal = await MockJwtAuthenticator("local-user").authenticate("Bearer any-value")

        assert principal.subject == "local-user"
        assert principal.claims == {"sub": "local-user"}

    async def test_when_local_mock_has_no_bearer_value_expect_authentication_error(self) -> None:
        authenticator = MockJwtAuthenticator("local-user")

        with pytest.raises(AuthenticationError, match="missing authorization"):
            await authenticator.authenticate(None)

    def test_when_mock_auth_is_enabled_expect_mock_authenticator(self) -> None:
        authenticator = create_authenticator(AuthSettings(mock_enabled=True))

        assert isinstance(authenticator, MockJwtAuthenticator)


class TestJwtAuthenticationMiddleware:
    def test_when_request_limit_is_reached_expect_next_request_rejected(self) -> None:
        middleware = object.__new__(JwtAuthenticationMiddleware)
        middleware._max_requests_per_minute = 1
        middleware._requests_by_subject = defaultdict(deque)

        assert middleware._allow_request("user-1") is True
        assert middleware._allow_request("user-1") is False

    def test_when_existing_request_is_expired_expect_new_request_allowed(self) -> None:
        middleware = object.__new__(JwtAuthenticationMiddleware)
        middleware._max_requests_per_minute = 1
        middleware._requests_by_subject = defaultdict(deque)
        middleware._requests_by_subject["user-1"].append(datetime.now(UTC) - timedelta(minutes=2))

        assert middleware._allow_request("user-1") is True

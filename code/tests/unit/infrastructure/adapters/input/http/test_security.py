from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import jwt
import pytest
from fastapi import Request
from starlette.responses import Response

from evalscore.config import AuthSettings
from evalscore.infrastructure.adapters.input.http import security
from evalscore.infrastructure.adapters.input.http.security import (
    AuthenticationError,
    JwtAuthenticationMiddleware,
    JwtAuthenticator,
    MockJwtAuthenticator,
    SecurityHeadersMiddleware,
    create_authenticator,
)


class TestJwtAuthenticator:
    @pytest.fixture
    def settings(self) -> AuthSettings:
        return AuthSettings(
            issuer="https://issuer.example",
            audience="evalscore-api",
            jwks_url="https://issuer.example/.well-known/jwks.json",
        )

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

    def test_when_required_oidc_setting_is_missing_expect_initialization_error(self) -> None:
        with pytest.raises(ValueError, match="OIDC settings"):
            JwtAuthenticator(AuthSettings(mock_enabled=True))

    async def test_when_signed_token_is_valid_expect_authenticated_principal(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        signing_key = object()
        monkeypatch.setattr(authenticator, "_read_header", _jwks_header)
        monkeypatch.setattr(authenticator, "_find_signing_key", AsyncMock(return_value=signing_key))
        monkeypatch.setattr(
            security.jwt,
            "decode",
            lambda *_args, **_kwargs: {
                "sub": "alice",
                "iss": settings.issuer,
                "aud": settings.audience,
            },
        )

        principal = await authenticator.authenticate("Bearer signed-token")

        assert principal.subject == "alice"
        assert principal.claims["sub"] == "alice"

    @pytest.mark.parametrize("claims", [{}, {"sub": ""}])
    async def test_when_token_has_no_subject_expect_authentication_error(
        self, settings: AuthSettings, monkeypatch, claims: dict[str, str]
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        monkeypatch.setattr(authenticator, "_read_header", _jwks_header)
        monkeypatch.setattr(authenticator, "_find_signing_key", AsyncMock(return_value=object()))
        monkeypatch.setattr(security.jwt, "decode", lambda *_args, **_kwargs: claims)

        with pytest.raises(AuthenticationError, match="subject"):
            await authenticator.authenticate("Bearer signed-token")

    async def test_when_token_signature_is_invalid_expect_authentication_error(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        monkeypatch.setattr(authenticator, "_read_header", _jwks_header)
        monkeypatch.setattr(authenticator, "_find_signing_key", AsyncMock(return_value=object()))

        def invalid_token(*_args: object, **_kwargs: object) -> dict[str, str]:
            raise jwt.InvalidTokenError("invalid signature")

        monkeypatch.setattr(security.jwt, "decode", invalid_token)

        with pytest.raises(AuthenticationError, match="invalid access token"):
            await authenticator.authenticate("Bearer signed-token")

    def test_when_token_header_is_supported_expect_key_selection_header(self, monkeypatch) -> None:
        monkeypatch.setattr(
            security.jwt, "get_unverified_header", lambda _: {"alg": "RS256", "kid": "key-1"}
        )

        assert JwtAuthenticator._read_header("token") == {"alg": "RS256", "kid": "key-1"}

    def test_when_token_header_cannot_be_read_expect_authentication_error(
        self, monkeypatch
    ) -> None:
        def malformed_header(_: str) -> dict[str, str]:
            raise jwt.DecodeError("malformed")

        monkeypatch.setattr(security.jwt, "get_unverified_header", malformed_header)

        with pytest.raises(AuthenticationError, match="invalid access token"):
            JwtAuthenticator._read_header("token")

    @pytest.mark.parametrize("header", [{"alg": "HS256", "kid": "key-1"}, {"alg": "RS256"}])
    def test_when_token_header_is_unsupported_expect_authentication_error(
        self, monkeypatch, header: dict[str, str]
    ) -> None:
        monkeypatch.setattr(security.jwt, "get_unverified_header", lambda _: header)

        with pytest.raises(AuthenticationError, match="unsupported"):
            JwtAuthenticator._read_header("token")

    async def test_when_jwks_is_cached_expect_single_http_request(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        client = _StubAsyncClient(_jwks_response({"keys": []}))
        monkeypatch.setattr(security.httpx, "AsyncClient", lambda **_kwargs: client)
        authenticator = JwtAuthenticator(settings)

        first = await authenticator._get_jwks()
        second = await authenticator._get_jwks()

        assert first == {"keys": []}
        assert second == first
        assert client.get_calls == 1

    async def test_when_jwks_response_is_invalid_expect_authentication_error(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        client = _StubAsyncClient(_jwks_response({"notKeys": []}))
        monkeypatch.setattr(security.httpx, "AsyncClient", lambda **_kwargs: client)

        with pytest.raises(AuthenticationError, match="invalid JWKS"):
            await JwtAuthenticator(settings)._get_jwks()

    async def test_when_jwks_request_fails_expect_authentication_error(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        monkeypatch.setattr(security.httpx, "AsyncClient", _FailingAsyncClient)

        with pytest.raises(AuthenticationError, match="unable to validate"):
            await JwtAuthenticator(settings)._get_jwks()

    async def test_when_jwks_contains_matching_key_expect_signing_key(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        authenticator._get_jwks = AsyncMock(
            return_value={"keys": [{"kid": "key-1", "kty": "RSA", "n": "modulus"}]}
        )
        key = object()
        monkeypatch.setattr(
            security,
            "get_default_algorithms",
            lambda: {"RS256": _JwkAlgorithm(key)},
        )

        assert await authenticator._find_signing_key({"alg": "RS256", "kid": "key-1"}) is key

    async def test_when_jwks_key_is_invalid_expect_authentication_error(
        self, settings: AuthSettings, monkeypatch
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        authenticator._get_jwks = AsyncMock(return_value={"keys": [{"kid": "key-1", "kty": "RSA"}]})
        monkeypatch.setattr(security, "get_default_algorithms", lambda: {})

        with pytest.raises(AuthenticationError, match="invalid signing key"):
            await authenticator._find_signing_key({"alg": "RS256", "kid": "key-1"})

    async def test_when_jwks_has_no_matching_key_expect_authentication_error(
        self, settings: AuthSettings
    ) -> None:
        authenticator = JwtAuthenticator(settings)
        authenticator._get_jwks = AsyncMock(return_value={"keys": []})

        with pytest.raises(AuthenticationError, match="unknown signing key"):
            await authenticator._find_signing_key({"alg": "RS256", "kid": "key-1"})


class _StubAsyncClient:
    def __init__(self, response: httpx.Response) -> None:
        self._response = response
        self.get_calls = 0

    async def __aenter__(self) -> "_StubAsyncClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def get(self, _: str) -> httpx.Response:
        self.get_calls += 1
        return self._response


def _jwks_response(payload: dict[str, object]) -> httpx.Response:
    return httpx.Response(
        200,
        json=payload,
        request=httpx.Request("GET", "https://issuer.example/.well-known/jwks.json"),
    )


def _jwks_header(_: str) -> dict[str, str]:
    return {"alg": "RS256", "kid": "key-1"}


class _FailingAsyncClient:
    def __init__(self, **_: object) -> None:
        pass

    async def __aenter__(self) -> "_FailingAsyncClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def get(self, _: str) -> httpx.Response:
        raise httpx.ConnectError("offline")


class _JwkAlgorithm:
    def __init__(self, key: object) -> None:
        self._key = key

    def from_jwk(self, _: str) -> object:
        return self._key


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

    async def test_when_request_is_public_expect_next_handler_called(self) -> None:
        middleware = _middleware(MockJwtAuthenticator("local-user"))
        next_handler = AsyncMock(return_value=Response(status_code=204))

        response = await middleware.dispatch(_request("/docs"), next_handler)

        assert response.status_code == 204
        next_handler.assert_awaited_once()

    async def test_when_authentication_fails_expect_unauthorized_problem(self) -> None:
        middleware = _middleware(_RejectingAuthenticator())

        response = await middleware.dispatch(_request("/evaluations"), AsyncMock())

        assert response.status_code == 401
        assert response.media_type == "application/problem+json"

    async def test_when_limit_is_exceeded_expect_too_many_requests_problem(self) -> None:
        middleware = _middleware(MockJwtAuthenticator("local-user"), max_requests_per_minute=0)

        response = await middleware.dispatch(
            _request("/evaluations", authorization="Bearer token"), AsyncMock()
        )

        assert response.status_code == 429
        assert response.headers["retry-after"] == "60"

    async def test_when_request_is_authenticated_expect_principal_on_request_state(self) -> None:
        middleware = _middleware(MockJwtAuthenticator("local-user"))
        request = _request("/evaluations", authorization="Bearer token")
        next_handler = AsyncMock(return_value=Response(status_code=200))

        response = await middleware.dispatch(request, next_handler)

        assert response.status_code == 200
        assert request.state.principal.subject == "local-user"

    async def test_when_request_is_authenticated_expect_subject_only_while_handled(self) -> None:
        middleware = _middleware(MockJwtAuthenticator("local-user"))
        seen: list[str | None] = []

        async def next_handler(_: Request) -> Response:
            seen.append(security.current_subject())
            return Response(status_code=200)

        await middleware.dispatch(_request("/prompts", authorization="Bearer token"), next_handler)

        assert seen == ["local-user"]
        assert security.current_subject() is None


class TestSecurityHeadersMiddleware:
    @pytest.mark.parametrize("scheme", ["http", "https"])
    async def test_when_response_is_returned_expect_security_headers(self, scheme: str) -> None:
        middleware = object.__new__(SecurityHeadersMiddleware)

        response = await middleware.dispatch(
            _request("/evaluations", scheme=scheme), AsyncMock(return_value=Response())
        )

        content_security_policy = "default-src 'self'; frame-ancestors 'none'"
        assert response.headers["content-security-policy"] == content_security_policy
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert response.headers["permissions-policy"] == "geolocation=(), microphone=(), camera=()"
        assert ("strict-transport-security" in response.headers) is (scheme == "https")


class _RejectingAuthenticator:
    async def authenticate(self, _: str | None):
        raise AuthenticationError("invalid")


def _middleware(authenticator, max_requests_per_minute: int = 120) -> JwtAuthenticationMiddleware:
    middleware = object.__new__(JwtAuthenticationMiddleware)
    middleware._authenticator = authenticator
    middleware._max_requests_per_minute = max_requests_per_minute
    middleware._requests_by_subject = defaultdict(deque)
    return middleware


def _request(path: str, authorization: str | None = None, scheme: str = "https") -> Request:
    headers = [] if authorization is None else [(b"authorization", authorization.encode())]
    return Request(
        {
            "type": "http",
            "method": "GET",
            "scheme": scheme,
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "headers": headers,
            "server": ("testserver", 443),
        }
    )

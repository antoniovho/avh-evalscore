"""JWT authentication and HTTP hardening for the public API."""

import json
import logging
from collections import defaultdict, deque
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from typing import Any, Protocol

import httpx
import jwt
from fastapi import HTTPException, Request
from jwt.algorithms import get_default_algorithms
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from evalscore.config import AuthSettings

logger = logging.getLogger(__name__)
_SUPPORTED_ALGORITHMS = frozenset({"RS256", "RS384", "RS512", "ES256", "ES384", "ES512"})


# Documentation and unauthenticated health probes.
_PUBLIC_PATHS = frozenset({"/docs", "/openapi.json", "/redoc", "/health/live", "/health/ready"})

# Generated controllers do not receive the request, so the subject travels in the context.
_current_subject: ContextVar[str | None] = ContextVar("evalscore_current_subject", default=None)


def current_subject() -> str | None:
    """Return the authenticated subject of the request being handled, if any."""
    return _current_subject.get()


def require_authenticated_request() -> None:
    """Generated route dependencies defer to the JWT/ingestion middleware decision."""
    if current_subject() is None:
        raise HTTPException(status_code=401, detail="Authentication required")


class AuthenticationError(Exception):
    """Raised when an inbound bearer token cannot be authenticated."""


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Authenticated token claims made available to downstream HTTP handlers."""

    subject: str
    claims: dict[str, Any]


class Authenticator(Protocol):
    """Authenticate one inbound request and return its caller identity."""

    async def authenticate(self, authorization: str | None) -> AuthenticatedPrincipal:
        """Validate a bearer value and return the authenticated principal."""
        ...


class JwtAuthenticator:
    """Validate OIDC access tokens against a configured, cached JWKS document."""

    def __init__(self, settings: AuthSettings) -> None:
        if settings.issuer is None or settings.audience is None or settings.jwks_url is None:
            raise ValueError("OIDC settings are required when mock authentication is disabled")
        self._settings = settings
        self._issuer = settings.issuer
        self._audience = settings.audience
        self._jwks_url = settings.jwks_url
        self._jwks: dict[str, Any] | None = None
        self._jwks_expires_at: datetime | None = None

    async def authenticate(self, authorization: str | None) -> AuthenticatedPrincipal:
        """Authenticate a bearer token and return its verified subject and claims."""
        token = self._extract_bearer_token(authorization)
        header = self._read_header(token)
        signing_key = await self._find_signing_key(header)
        try:
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=[header["alg"]],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as error:
            raise AuthenticationError("invalid access token") from error
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise AuthenticationError("invalid access token subject")
        return AuthenticatedPrincipal(subject=subject, claims=claims)

    @staticmethod
    def _extract_bearer_token(authorization: str | None) -> str:
        if authorization is None:
            raise AuthenticationError("missing authorization header")
        scheme, separator, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not separator or not token.strip():
            raise AuthenticationError("invalid authorization header")
        return token.strip()

    @staticmethod
    def _read_header(token: str) -> dict[str, str]:
        try:
            # The header selects a JWKS key only; jwt.decode verifies the signature below.
            header = jwt.get_unverified_header(token)  # NOSONAR
        except jwt.PyJWTError as error:
            raise AuthenticationError("invalid access token") from error
        algorithm = header.get("alg")
        key_identifier = header.get("kid")
        if algorithm not in _SUPPORTED_ALGORITHMS or not isinstance(key_identifier, str):
            raise AuthenticationError("unsupported access token")
        return {"alg": algorithm, "kid": key_identifier}

    async def _find_signing_key(self, header: dict[str, str]) -> Any:
        jwks = await self._get_jwks()
        for key in jwks.get("keys", []):
            if key.get("kid") == header["kid"] and key.get("kty") in {"RSA", "EC"}:
                try:
                    return get_default_algorithms()[header["alg"]].from_jwk(json.dumps(key))
                except (KeyError, jwt.PyJWTError, ValueError) as error:
                    raise AuthenticationError("invalid signing key") from error
        raise AuthenticationError("unknown signing key")

    async def _get_jwks(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        if (
            self._jwks is not None
            and self._jwks_expires_at is not None
            and now < self._jwks_expires_at
        ):
            return self._jwks
        try:
            async with httpx.AsyncClient(follow_redirects=False, timeout=5.0) as client:
                response = await client.get(str(self._jwks_url))
                response.raise_for_status()
                document = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise AuthenticationError("unable to validate access token") from error
        if not isinstance(document, dict) or not isinstance(document.get("keys"), list):
            raise AuthenticationError("invalid JWKS document")
        self._jwks = document
        self._jwks_expires_at = now + timedelta(seconds=self._settings.jwks_cache_seconds)
        return document


class MockJwtAuthenticator:
    """Authenticate local development requests without contacting an OIDC provider."""

    def __init__(self, subject: str) -> None:
        self._subject = subject

    # This implementation must satisfy the asynchronous Authenticator protocol.
    async def authenticate(self, authorization: str | None) -> AuthenticatedPrincipal:  # NOSONAR
        """Require bearer syntax while returning the configured local identity."""
        JwtAuthenticator._extract_bearer_token(authorization)
        return AuthenticatedPrincipal(subject=self._subject, claims={"sub": self._subject})


def create_authenticator(settings: AuthSettings) -> Authenticator:
    """Select mock authentication locally or signed JWT verification otherwise."""
    if settings.mock_enabled:
        logger.warning("AUTH_MOCK_ENABLED is active; bearer tokens are not verified")
        return MockJwtAuthenticator(settings.mock_subject)
    return JwtAuthenticator(settings)


class JwtAuthenticationMiddleware(BaseHTTPMiddleware):
    """Require a valid JWT for API endpoints and apply subject-aware rate limiting."""

    def __init__(
        self,
        app: Any,
        authenticator: Authenticator,
        max_requests_per_minute: int = 120,
        ingestion_api_key: str | None = None,
        ingestion_header: str = "X-Evalscore-Ingestion-Key",
    ) -> None:
        super().__init__(app)
        self._authenticator = authenticator
        self._ingestion_api_key = ingestion_api_key
        self._ingestion_header = ingestion_header
        self._max_requests_per_minute = max_requests_per_minute
        self._requests_by_subject: defaultdict[str, deque[datetime]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        if request.url.path in _PUBLIC_PATHS:
            return await call_next(request)
        try:
            principal = await self._authenticate(request)
        except AuthenticationError:
            logger.warning("rejected unauthenticated API request")
            return _problem_response(401, "Unauthorized", "A valid bearer token is required.")
        if not self._allow_request(principal.subject):
            logger.warning("rate limit exceeded for authenticated subject")
            return _problem_response(
                429,
                "Too Many Requests",
                "Too many requests. Try again later.",
                headers={"Retry-After": "60"},
            )
        request.state.principal = principal
        token = _current_subject.set(principal.subject)
        try:
            return await call_next(request)
        finally:
            _current_subject.reset(token)

    async def _authenticate(self, request: Request) -> AuthenticatedPrincipal:
        if (
            request.method == "POST"
            and request.url.path == "/v1/traces"
            and self._ingestion_api_key
        ):
            supplied = request.headers.get(self._ingestion_header)
            if supplied is not None and compare_digest(
                supplied.encode(), self._ingestion_api_key.encode()
            ):
                return AuthenticatedPrincipal(subject="trace-ingestion", claims={})
        return await self._authenticator.authenticate(request.headers.get("authorization"))

    def _allow_request(self, subject: str) -> bool:
        now = datetime.now(UTC)
        threshold = now - timedelta(minutes=1)
        requests = self._requests_by_subject[subject]
        while requests and requests[0] <= threshold:
            requests.popleft()
        if len(requests) >= self._max_requests_per_minute:
            return False
        requests.append(now)
        return True


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply browser and transport protections to all HTTP responses."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


def _problem_response(
    status_code: int,
    title: str,
    detail: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "type": f"https://avh-evalscore/errors/{status_code}",
            "title": title,
            "status": status_code,
            "detail": detail,
        },
        headers=headers,
        media_type="application/problem+json",
    )

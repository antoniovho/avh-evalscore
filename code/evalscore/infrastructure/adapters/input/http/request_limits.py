"""ASGI guard that stops reading oversized bulk-import request bodies."""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.input.rest.evaluations.case_jsonl import (
    MAX_IMPORT_BYTES,
    size_limit_error,
)

_IMPORT_PATH_SUFFIX = ":import"


class ImportBodyLimitMiddleware:
    """Reject ``:import`` bodies above the import limit without buffering them whole.

    The check runs while the endpoint reads the body, so the resulting domain error
    is rendered by the regular problem-details handler.
    """

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_IMPORT_BYTES) -> None:
        self._app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not (
            scope["path"].endswith(_IMPORT_PATH_SUFFIX) or scope["path"] == "/v1/traces"
        ):
            await self._app(scope, receive, send)
            return
        declared_length = _declared_length(scope)
        received = 0

        def limit_error():
            if scope["path"] == "/v1/traces":
                return ValidationError("The trace import exceeds the maximum size of 5 MiB.")
            return size_limit_error()

        async def limited_receive() -> Message:
            nonlocal received
            if declared_length is not None and declared_length > self._max_bytes:
                raise limit_error()
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self._max_bytes:
                    raise limit_error()
            return message

        await self._app(scope, limited_receive, send)


def _declared_length(scope: Scope) -> int | None:
    for name, value in scope["headers"]:
        if name == b"content-length":
            try:
                return int(value)
            except ValueError:
                return None
    return None

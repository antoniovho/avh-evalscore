import pytest
from starlette.types import Message, Receive, Scope, Send

from evalscore.domain.model.exceptions.case_import_errors import CaseImportLimitExceededError
from evalscore.infrastructure.adapters.input.http.request_limits import ImportBodyLimitMiddleware

IMPORT_PATH = "/v1/evaluations/123/cases:import"


def _scope(path: str = IMPORT_PATH, content_length: str | None = None) -> Scope:
    headers = [(b"content-length", content_length.encode())] if content_length else []
    return {"type": "http", "path": path, "headers": headers}


def _receive_chunks(*chunks: bytes) -> Receive:
    messages: list[Message] = [
        {"type": "http.request", "body": chunk, "more_body": index < len(chunks) - 1}
        for index, chunk in enumerate(chunks)
    ]

    async def receive() -> Message:
        return messages.pop(0)

    return receive


async def _send(message: Message) -> None:
    return None


class _BodyReader:
    def __init__(self) -> None:
        self.body = b""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        more_body = True
        while more_body:
            message = await receive()
            self.body += message.get("body", b"")
            more_body = message.get("more_body", False)


class TestImportBodyLimitMiddleware:
    async def test_when_import_body_is_within_limit_expect_body_forwarded(self) -> None:
        reader = _BodyReader()

        await ImportBodyLimitMiddleware(reader, max_bytes=6)(
            _scope(content_length="6"), _receive_chunks(b"abc", b"def"), _send
        )

        assert reader.body == b"abcdef"

    async def test_when_declared_length_exceeds_limit_expect_limit_error(self) -> None:
        middleware = ImportBodyLimitMiddleware(_BodyReader(), max_bytes=4)

        with pytest.raises(CaseImportLimitExceededError):
            await middleware(_scope(content_length="5"), _receive_chunks(b"a"), _send)

    async def test_when_streamed_body_exceeds_limit_expect_limit_error(self) -> None:
        middleware = ImportBodyLimitMiddleware(_BodyReader(), max_bytes=4)

        with pytest.raises(CaseImportLimitExceededError):
            await middleware(_scope(), _receive_chunks(b"abc", b"de"), _send)

    async def test_when_path_is_not_an_import_expect_body_unrestricted(self) -> None:
        reader = _BodyReader()

        await ImportBodyLimitMiddleware(reader, max_bytes=1)(
            _scope("/v1/evaluations", content_length="5"), _receive_chunks(b"abcde"), _send
        )

        assert reader.body == b"abcde"

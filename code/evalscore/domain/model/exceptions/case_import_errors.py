"""Failures that reject a bulk evaluation-case import as a whole."""

from dataclasses import dataclass

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


@dataclass(frozen=True)
class CaseImportRecordError:
    """A client-safe reason why one line of an import was rejected."""

    line_number: int
    detail: str


class MalformedCaseImportError(DomainException):
    """Raised when one or more import lines are not JSON objects."""

    def __init__(self, invalid_records: tuple[CaseImportRecordError, ...]) -> None:
        super().__init__(
            error=DomainError.INVALID_JSONL,
            origin=ErrorOrigin.USER,
            error_description="One or more lines are not valid JSON objects.",
        )
        self.invalid_records = invalid_records


class InvalidCaseImportError(DomainException):
    """Raised when one or more import records are not valid evaluation cases."""

    def __init__(self, invalid_records: tuple[CaseImportRecordError, ...]) -> None:
        super().__init__(
            error=DomainError.INVALID_EVALUATION_CASE,
            origin=ErrorOrigin.USER,
            error_description="One or more JSONL records are not valid evaluation cases.",
        )
        self.invalid_records = invalid_records


class CaseImportLimitExceededError(DomainException):
    """Raised when an import exceeds its size or record-count limit."""

    def __init__(self, error_description: str, line_number: int | None = None) -> None:
        super().__init__(
            error=DomainError.PAYLOAD_TOO_LARGE,
            origin=ErrorOrigin.USER,
            error_description=error_description,
        )
        self.line_number = line_number

"""JSON Lines encoding of evaluation cases for bulk import and export."""

import json
from collections.abc import Iterable
from typing import Any

from avh_evalscore_server.models.create_multi_turn_evaluation_case_request import (
    CreateMultiTurnEvaluationCaseRequest,
)
from avh_evalscore_server.models.create_single_turn_evaluation_case_request import (
    CreateSingleTurnEvaluationCaseRequest,
)
from avh_evalscore_server.models.create_trajectory_evaluation_case_request import (
    CreateTrajectoryEvaluationCaseRequest,
)
from pydantic import ValidationError as PydanticValidationError

from evalscore.application.commands.evaluations import ImportedEvaluationCase
from evalscore.domain.model.exceptions.case_import_errors import (
    CaseImportLimitExceededError,
    CaseImportRecordError,
    InvalidCaseImportError,
    MalformedCaseImportError,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    ApiCreateCase,
    EvaluationRestMapper,
)

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_RECORDS = 1000
_MAX_ERRORS_PER_RECORD = 3
_UTF8_BOM = b"\xef\xbb\xbf"
_CASE_REQUESTS: dict[str, type[ApiCreateCase]] = {
    "SINGLE_TURN": CreateSingleTurnEvaluationCaseRequest,
    "MULTI_TURN": CreateMultiTurnEvaluationCaseRequest,
    "TRAJECTORY": CreateTrajectoryEvaluationCaseRequest,
}
_INVALID_JSON = "The line is not valid JSON."
_NOT_AN_OBJECT = "The line is not a JSON object."


def size_limit_error() -> CaseImportLimitExceededError:
    """Return the failure for a document larger than the import size limit."""
    return CaseImportLimitExceededError("The JSONL document exceeds the maximum size of 5 MiB.")


def parse_case_import(document: bytes) -> tuple[ImportedEvaluationCase, ...]:
    """Parse and validate a JSONL import document, rejecting it as a whole on any error.

    Malformed lines raise ``MalformedCaseImportError`` (400) before any record is
    validated as a case; invalid cases raise ``InvalidCaseImportError`` (422). Problem
    details describe the failing field and rule but never echo submitted values.
    """
    if len(document) > MAX_IMPORT_BYTES:
        raise size_limit_error()
    lines = _record_lines(document.removeprefix(_UTF8_BOM))
    objects: list[tuple[int, dict[str, Any]]] = []
    malformed: list[CaseImportRecordError] = []
    for line_number, line in lines:
        value, detail = _json_object(line)
        if value is None:
            malformed.append(CaseImportRecordError(line_number, detail))
        else:
            objects.append((line_number, value))
    if malformed:
        raise MalformedCaseImportError(tuple(malformed))
    records: list[ImportedEvaluationCase] = []
    invalid: list[CaseImportRecordError] = []
    for line_number, value in objects:
        try:
            content = EvaluationRestMapper.to_case_content(_case_request(value))
        except PydanticValidationError as error:
            invalid.append(CaseImportRecordError(line_number, _schema_detail(error)))
        except (ValidationError, _UnsupportedKindError) as error:
            invalid.append(CaseImportRecordError(line_number, str(error)))
        else:
            records.append(ImportedEvaluationCase(line_number=line_number, content=content))
    if invalid:
        raise InvalidCaseImportError(tuple(invalid))
    return tuple(records)


def serialize_cases(records: Iterable[dict[str, Any]]) -> str:
    """Encode create-request-shaped case objects as a JSON Lines document."""
    return "".join(
        json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n" for record in records
    )


class _UnsupportedKindError(Exception):
    """A record whose discriminator does not name a known case kind."""


def _record_lines(document: bytes) -> list[tuple[int, bytes]]:
    """Return non-blank lines with their 1-based physical line numbers."""
    lines: list[tuple[int, bytes]] = []
    for index, line in enumerate(document.split(b"\n"), start=1):
        if not line.strip():
            continue
        if len(lines) == MAX_IMPORT_RECORDS:
            raise CaseImportLimitExceededError(
                f"The JSONL document exceeds the maximum of {MAX_IMPORT_RECORDS:,} records "
                f"at line {index:,}.",
                line_number=index,
            )
        lines.append((index, line))
    return lines


def _json_object(line: bytes) -> tuple[dict[str, Any] | None, str]:
    try:
        value = json.loads(line.decode("utf-8"), parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, _INVALID_JSON
    if not isinstance(value, dict):
        return None, _NOT_AN_OBJECT
    return value, ""


def _reject_constant(constant: str) -> Any:
    raise ValueError(f"{constant} is not standard JSON")


def _case_request(value: dict[str, Any]) -> ApiCreateCase:
    request_type = (
        _CASE_REQUESTS.get(value.get("kind")) if isinstance(value.get("kind"), str) else None
    )
    if request_type is None:
        raise _UnsupportedKindError(f"kind must be one of {', '.join(_CASE_REQUESTS)}.")
    return request_type.model_validate(value)


def _schema_detail(error: PydanticValidationError) -> str:
    """Describe schema violations by location and rule, without the submitted values."""
    problems = [
        f"{'.'.join(str(part) for part in item['loc']) or 'record'}: {item['msg']}"
        for item in error.errors(include_url=False, include_input=False)[:_MAX_ERRORS_PER_RECORD]
    ]
    return "; ".join(problems) + "."

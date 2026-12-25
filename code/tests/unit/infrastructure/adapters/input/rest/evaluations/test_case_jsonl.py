import json
from dataclasses import replace

import pytest

from evalscore.domain.model.evaluations.evaluation_case import EvaluationCaseKind
from evalscore.domain.model.exceptions.case_import_errors import (
    CaseImportLimitExceededError,
    CaseImportRecordError,
    InvalidCaseImportError,
    MalformedCaseImportError,
)
from evalscore.infrastructure.adapters.input.rest.evaluations.case_jsonl import (
    MAX_IMPORT_BYTES,
    MAX_IMPORT_RECORDS,
    parse_case_import,
    serialize_cases,
)
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)
from tests.mothers.evaluations import a_case_details, a_trajectory_case

SINGLE_TURN = {"kind": "SINGLE_TURN", "input": "Where is my order?", "tags": ["orders"]}
MULTI_TURN = {
    "kind": "MULTI_TURN",
    "messages": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
}


def _document(*lines: object) -> bytes:
    return "\n".join(line if isinstance(line, str) else json.dumps(line) for line in lines).encode()


class TestParseCaseImport:
    def test_when_records_are_valid_expect_contents_with_physical_line_numbers(self) -> None:
        document = b"\xef\xbb\xbf" + _document(SINGLE_TURN, "", "   ", MULTI_TURN) + b"\n"

        records = parse_case_import(document)

        assert [record.line_number for record in records] == [1, 4]
        assert records[0].content.kind is EvaluationCaseKind.SINGLE_TURN
        assert records[0].content.details.tags == ("orders",)
        assert records[1].content.kind is EvaluationCaseKind.MULTI_TURN

    def test_when_document_is_empty_expect_no_records(self) -> None:
        assert parse_case_import(b"\n\n") == ()

    def test_when_lines_are_not_json_objects_expect_malformed_error_for_each_line(self) -> None:
        document = _document(SINGLE_TURN, "{not json", "[1, 2]", '{"score": NaN}')

        with pytest.raises(MalformedCaseImportError) as raised:
            parse_case_import(document)

        assert raised.value.invalid_records == (
            CaseImportRecordError(2, "The line is not valid JSON."),
            CaseImportRecordError(3, "The line is not a JSON object."),
            CaseImportRecordError(4, "The line is not valid JSON."),
        )

    def test_when_line_is_not_utf8_expect_malformed_error(self) -> None:
        with pytest.raises(MalformedCaseImportError) as raised:
            parse_case_import(b'{"kind": "\xff"}')

        assert raised.value.invalid_records[0].line_number == 1

    def test_when_records_break_case_rules_expect_invalid_error_without_values(self) -> None:
        secret = "s3cr3t-value"
        document = _document(
            SINGLE_TURN,
            {"kind": "UNKNOWN", "input": secret},
            {"kind": "SINGLE_TURN", "input": secret, "tags": "not-a-list"},
            {"kind": "SINGLE_TURN", "input": secret, "tags": ["a", "a"]},
        )

        with pytest.raises(InvalidCaseImportError) as raised:
            parse_case_import(document)

        records = raised.value.invalid_records
        assert [record.line_number for record in records] == [2, 3, 4]
        assert "kind must be one of SINGLE_TURN, MULTI_TURN, TRAJECTORY" in records[0].detail
        assert records[1].detail.startswith("tags:")
        assert "unique" in records[2].detail
        assert all(secret not in record.detail for record in records)

    def test_when_record_variables_are_nested_deeply_expect_invalid_error(self) -> None:
        line = (
            '{"kind":"SINGLE_TURN","input":"x","variables":{"a":' + "[" * 1_000 + "]" * 1_000 + "}}"
        )

        with pytest.raises(InvalidCaseImportError) as raised:
            parse_case_import(line.encode())

        assert raised.value.invalid_records[0].line_number == 1
        assert "nested at most 32 levels" in raised.value.invalid_records[0].detail

    def test_when_document_has_too_many_records_expect_limit_error_at_first_extra_line(
        self,
    ) -> None:
        document = _document("", *([SINGLE_TURN] * (MAX_IMPORT_RECORDS + 1)))

        with pytest.raises(CaseImportLimitExceededError) as raised:
            parse_case_import(document)

        assert raised.value.line_number == MAX_IMPORT_RECORDS + 2

    def test_when_document_has_exactly_the_record_limit_expect_all_records(self) -> None:
        records = parse_case_import(_document(*([SINGLE_TURN] * MAX_IMPORT_RECORDS)))

        assert len(records) == MAX_IMPORT_RECORDS

    def test_when_document_exceeds_size_limit_expect_limit_error_without_line(self) -> None:
        with pytest.raises(CaseImportLimitExceededError) as raised:
            parse_case_import(b" " * (MAX_IMPORT_BYTES + 1))

        assert raised.value.line_number is None


class TestSerializeCases:
    def test_when_cases_are_exported_expect_one_compact_line_each(self) -> None:
        document = serialize_cases([{"kind": "SINGLE_TURN", "input": "¿Dónde?"}, {"a": 1}])

        assert document == '{"kind":"SINGLE_TURN","input":"¿Dónde?"}\n{"a":1}\n'

    def test_when_export_is_reimported_expect_same_case_content(self) -> None:
        evaluation_case = replace(a_trajectory_case(), details=a_case_details())
        document = serialize_cases([EvaluationRestMapper.to_case_export_record(evaluation_case)])

        (record,) = parse_case_import(document.encode())

        assert record.content.details == evaluation_case.details
        assert record.content.expected_steps == evaluation_case.expected_steps
        assert record.content.input == evaluation_case.input
        assert "id" not in json.loads(document)

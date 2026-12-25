from dataclasses import replace

import pytest

from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCaseDetails,
    EvaluationCaseField,
    ExpectedTool,
)
from evalscore.domain.model.exceptions.validation_error import ValidationError
from tests.mothers.evaluations import a_case_details, a_trajectory_case

_DETAIL_FIELDS = (
    EvaluationCaseField.VARIABLES,
    EvaluationCaseField.CONTEXT,
    EvaluationCaseField.RETRIEVAL_CONTEXT,
    EvaluationCaseField.EXPECTED_TOOLS,
    EvaluationCaseField.TAGS,
)


class TestEvaluationCaseDetails:
    @pytest.mark.parametrize("field", _DETAIL_FIELDS)
    def test_when_case_has_details_expect_detail_fields_present(
        self, field: EvaluationCaseField
    ) -> None:
        evaluation_case = replace(a_trajectory_case(), details=a_case_details())

        assert evaluation_case.has_field(field)

    @pytest.mark.parametrize("field", _DETAIL_FIELDS)
    def test_when_case_has_no_details_expect_detail_fields_absent(
        self, field: EvaluationCaseField
    ) -> None:
        assert not a_trajectory_case().has_field(field)

    @pytest.mark.parametrize(
        ("details", "message"),
        [
            pytest.param(
                {"variables": {f"v{index}": index for index in range(101)}},
                "at most 100 variables",
                id="too-many-variables",
            ),
            pytest.param(
                {"variables": {"score": float("nan")}},
                "finite JSON values",
                id="non-finite-variable",
            ),
            pytest.param(
                {"variables": {"nested": [{"value": float("inf")}]}},
                "finite JSON values",
                id="nested-non-finite-variable",
            ),
            pytest.param({"context": ("",)}, "between 1 and 50000", id="empty-context"),
            pytest.param(
                {"retrieval_context": ("x" * 50_001,)},
                "between 1 and 50000",
                id="oversized-retrieval-context",
            ),
            pytest.param(
                {"context": ("passage",) * 101}, "at most 100 context", id="too-many-passages"
            ),
            pytest.param(
                {"expected_tools": (ExpectedTool("lookup"),) * 101},
                "at most 100 expected tools",
                id="too-many-tools",
            ),
            pytest.param({"tags": ("a", "a")}, "unique", id="duplicate-tags"),
            pytest.param({"tags": ("",)}, "between 1 and 100", id="empty-tag"),
            pytest.param(
                {"tags": tuple(f"t{index}" for index in range(51))},
                "at most 50 tags",
                id="too-many-tags",
            ),
        ],
    )
    def test_when_details_exceed_contract_limits_expect_validation_error(
        self, details: dict[str, object], message: str
    ) -> None:
        with pytest.raises(ValidationError, match=message):
            EvaluationCaseDetails(**details)  # type: ignore[arg-type]

    def test_when_variables_are_nested_too_deeply_expect_validation_error(self) -> None:
        nested: object = "leaf"
        for _ in range(5_000):
            nested = [nested]

        with pytest.raises(ValidationError, match="nested at most 32 levels"):
            EvaluationCaseDetails(variables={"deep": nested})

    def test_when_variables_are_nested_at_depth_limit_expect_details_accepted(self) -> None:
        nested: object = 1.5
        for _ in range(31):
            nested = {"next": nested}

        assert EvaluationCaseDetails(variables={"deep": nested}).variables["deep"] == nested

    def test_when_details_are_at_contract_limits_expect_details_accepted(self) -> None:
        details = EvaluationCaseDetails(
            variables={f"v{index}": index for index in range(100)},
            context=("x" * 50_000,) * 100,
            tags=tuple(f"t{index:02d}" + "x" * 96 for index in range(50)),
        )

        assert len(details.tags) == 50


class TestExpectedTool:
    @pytest.mark.parametrize("name", ["", "x" * 256], ids=["empty", "too-long"])
    def test_when_name_is_out_of_range_expect_validation_error(self, name: str) -> None:
        with pytest.raises(ValidationError, match="between 1 and 255"):
            ExpectedTool(name=name)

    def test_when_arguments_are_not_finite_expect_validation_error(self) -> None:
        with pytest.raises(ValidationError, match="finite JSON values"):
            ExpectedTool(name="lookup", arguments={"limit": float("-inf")})

    def test_when_arguments_are_json_values_expect_tool_accepted(self) -> None:
        tool = ExpectedTool(name="lookup", arguments={"ids": [1, 2.5, None, True, "x"]})

        assert tool.arguments == {"ids": [1, 2.5, None, True, "x"]}

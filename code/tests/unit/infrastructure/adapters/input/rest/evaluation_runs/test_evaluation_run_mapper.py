from dataclasses import replace
from datetime import UTC, datetime
from enum import Enum
from uuid import UUID

import pytest
from avh_evalscore_server.models.evaluation_result_sort_by import (
    EvaluationResultSortBy as ApiEvaluationResultSortBy,
)
from avh_evalscore_server.models.evaluation_result_status import (
    EvaluationResultStatus as ApiEvaluationResultStatus,
)
from avh_evalscore_server.models.evaluation_run_sort_by import (
    EvaluationRunSortBy as ApiEvaluationRunSortBy,
)
from avh_evalscore_server.models.evaluation_run_status import (
    EvaluationRunStatus as ApiEvaluationRunStatus,
)
from avh_evalscore_server.models.sort_order import SortOrder as ApiSortOrder
from fastapi.exceptions import RequestValidationError

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultSortBy,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResultStatus
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.traces.evaluation_trace import (
    EvaluationTrace,
    TraceStep,
    TraceStepKind,
)
from evalscore.infrastructure.adapters.input.rest.evaluation_runs.evaluation_run_mapper import (
    LISTING_PREVIEW_CHARS,
    EvaluationRunRestMapper,
)
from tests.mothers.application import FIXED_TIME
from tests.mothers.evaluations import (
    RUN_ID,
    a_decision_audit_entry,
    a_metric_result,
    a_result,
    a_run,
    an_enriched_trace,
    an_errored_result,
)
from tests.mothers.prompts import PROMPT_ID, a_local_prompt_snapshot

EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
CASE_ID = UUID("00000000-0000-0000-0000-000000000002")
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


class TestEvaluationRunRestMapper:
    @pytest.mark.parametrize(
        ("mapper", "identifiers", "filters", "expected"),
        [
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_runs_query,
                (EVALUATION_ID,),
                {"status": None},
                ListEvaluationRunsQuery(EVALUATION_ID, 0, 20),
                id="evaluation-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_case_runs_query,
                (EVALUATION_ID, CASE_ID),
                {"status": None},
                ListEvaluationCaseRunsQuery(EVALUATION_ID, CASE_ID, 0, 20),
                id="evaluation-case-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_run_results_query,
                (RUN_ID,),
                {
                    "passed": None,
                    "status": None,
                    "case_id": None,
                    "min_score": None,
                    "max_score": None,
                },
                ListEvaluationRunResultsQuery(RUN_ID, 0, 20),
                id="evaluation-run-results",
            ),
        ],
    )
    def test_when_list_parameters_are_omitted_expect_contract_defaults(
        self, mapper, identifiers, filters, expected
    ) -> None:
        query = mapper(*identifiers, offset=None, limit=None, order=None, sort_by=None, **filters)
        assert query == expected
        assert query.order is SortOrder.DESC
        assert query.sort_by is expected.sort_by

    @pytest.mark.parametrize(
        ("mapper", "identifiers", "sort_by", "filters", "expected"),
        [
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_runs_query,
                (EVALUATION_ID,),
                ApiEvaluationRunSortBy.FINISHED_AT,
                {"status": ApiEvaluationRunStatus.COMPLETED},
                ListEvaluationRunsQuery(
                    EVALUATION_ID,
                    4,
                    5,
                    EvaluationRunSortBy.FINISHED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.COMPLETED,
                ),
                id="evaluation-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_case_runs_query,
                (EVALUATION_ID, CASE_ID),
                ApiEvaluationRunSortBy.STARTED_AT,
                {"status": ApiEvaluationRunStatus.RUNNING},
                ListEvaluationCaseRunsQuery(
                    EVALUATION_ID,
                    CASE_ID,
                    4,
                    5,
                    EvaluationRunSortBy.STARTED_AT,
                    SortOrder.ASC,
                    EvaluationRunStatus.RUNNING,
                ),
                id="evaluation-case-runs",
            ),
            pytest.param(
                EvaluationRunRestMapper.to_list_evaluation_run_results_query,
                (RUN_ID,),
                ApiEvaluationResultSortBy.SCORE,
                {
                    "passed": False,
                    "status": ApiEvaluationResultStatus.ERROR,
                    "case_id": CASE_ID,
                    "min_score": 0.0,
                    "max_score": 0.8,
                },
                ListEvaluationRunResultsQuery(
                    RUN_ID,
                    4,
                    5,
                    EvaluationResultSortBy.SCORE,
                    SortOrder.ASC,
                    passed=False,
                    status=EvaluationResultStatus.ERROR,
                    case_id=CASE_ID,
                    min_score=0.0,
                    max_score=0.8,
                ),
                id="evaluation-run-results",
            ),
        ],
    )
    def test_when_list_parameters_use_api_enums_expect_typed_filters(
        self, mapper, identifiers, sort_by, filters, expected
    ) -> None:
        query = mapper(
            *identifiers, offset=4, limit=5, order=ApiSortOrder.ASC, sort_by=sort_by, **filters
        )
        assert query == expected
        assert query.order is SortOrder.ASC
        assert query.sort_by is expected.sort_by
        for field, value in filters.items():
            if isinstance(value, Enum):
                assert getattr(query, field) is getattr(expected, field)

    def test_when_min_score_exceeds_max_score_expect_request_validation_error(self) -> None:
        with pytest.raises(RequestValidationError) as raised:
            EvaluationRunRestMapper.to_list_evaluation_run_results_query(
                RUN_ID, None, None, None, None, None, None, None, min_score=0.8, max_score=0.2
            )

        assert raised.value.errors() == [
            {
                "type": "value_error",
                "loc": ("query", "minScore"),
                "msg": "minScore cannot be greater than maxScore",
                "input": None,
            }
        ]

    def test_when_metric_score_is_mapped_expect_judge_trace_and_verdict_preserved(self) -> None:
        result = a_result()

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        metric = response["metricScores"][0]
        assert {key: metric[key] for key in ("metricId", "kind", "status", "score", "passed")} == {
            "metricId": "accuracy",
            "kind": "G_EVAL",
            "status": "PASSED",
            "score": 1.0,
            "passed": True,
        }
        step = metric["judgeTrace"]["steps"][0]
        assert (step["kind"], step["input"], step["output"]) == (
            "MODEL",
            '{"prompt": "Judge the answer"}',
            '{"score": 1}',
        )
        assert step["metadata"] == {"role": "judge"}

    def test_when_metric_has_decision_audit_expect_entries_in_trace_order(self) -> None:
        metric = replace(a_metric_result(), decision_audit=(a_decision_audit_entry(),))
        result = replace(a_result(), metric_scores=(metric,))

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert response["metricScores"][0]["decisionAudit"] == [
            {
                "stepId": "model-1",
                "availableTools": ["get_order", "cancel_order"],
                "chosenAction": 'cancel_order({"orderId": "ORD-123"})',
                "verdict": "SUBOPTIMAL",
                "betterAlternative": 'get_order({"orderId": "ORD-123"})',
                "reason": "The order status was needed first.",
            }
        ]

    def test_when_metric_has_no_decision_audit_expect_field_absent(self) -> None:
        response = EvaluationRunRestMapper.to_evaluation_result(a_result()).to_dict()

        assert "decisionAudit" not in response["metricScores"][0]

    def test_when_errored_result_is_mapped_expect_every_metric_with_error_fields(self) -> None:
        result = an_errored_result()

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert [
            (metric["status"], metric["errorCode"], metric["score"])
            for metric in response["metricScores"]
        ] == [("ERROR", "EVALUATION_ENGINE_ERROR", None)]

    def test_when_errored_result_is_mapped_expect_status_error_and_null_verdict(self) -> None:
        result = an_errored_result()

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert response["status"] == "ERROR"
        assert response["errorCode"] == "EVALUATION_ENGINE_ERROR"
        assert response["errorMessage"] == "TimeoutError: judge did not answer"
        assert (response["score"], response["passed"], response["reasoning"]) == (None, None, None)
        assert response["output"] == "Order ORD-123 is dispatched."

    def test_when_evaluated_result_is_mapped_expect_status_and_null_error_fields(self) -> None:
        result = a_result()

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert response["status"] == "PASSED"
        assert (response["errorCode"], response["errorMessage"]) == (None, None)

    @pytest.mark.parametrize(
        ("summary", "expected"),
        [
            (None, None),
            (
                EvaluationRunSummary(passed=3, failed=1, errored=2),
                {"total": 6, "passed": 3, "failed": 1, "errored": 2},
            ),
        ],
        ids=["without-summary", "with-summary"],
    )
    def test_when_run_is_mapped_expect_optional_summary(
        self, summary: EvaluationRunSummary | None, expected: dict[str, int] | None
    ) -> None:
        run = replace(a_run(), summary=summary)

        response = EvaluationRunRestMapper.to_evaluation_run(run).to_dict()

        assert response.get("summary") == expected

    def test_when_run_has_prompt_snapshot_expect_pinned_prompt_exposed(self) -> None:
        run = replace(a_run(), prompt_snapshot=a_local_prompt_snapshot())

        response = EvaluationRunRestMapper.to_evaluation_run(run).to_dict()

        assert response["promptSnapshot"] == {
            "source": "LOCAL",
            "promptId": str(PROMPT_ID),
            "name": "support-agent",
            "version": 1,
            "template": None,
            "messages": [
                {"role": "system", "content": "You help {{customerName}} with {{topic}}."}
            ],
            "variables": ["customerName", "topic"],
            "contentSha256": None,
            "resolvedAt": FIXED_TIME,
        }

    def test_when_run_has_no_prompt_snapshot_expect_field_absent(self) -> None:
        response = EvaluationRunRestMapper.to_evaluation_run(a_run()).to_dict()

        assert "promptSnapshot" not in response

    def test_when_listed_result_has_long_output_and_step_expect_flagged_previews(self) -> None:
        long_step = TraceStep(
            kind=TraceStepKind.TOOL,
            name="search",
            input="i" * 60_000,
            output="short",
            started_at=NOW,
            finished_at=NOW,
        )
        result = replace(a_result(), output="o" * 60_000, trace=EvaluationTrace(steps=(long_step,)))

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        step = response["trace"]["steps"][0]
        assert len(response["output"]) == LISTING_PREVIEW_CHARS
        assert response["outputTruncated"] is True
        assert len(step["input"]) == LISTING_PREVIEW_CHARS
        assert (step["output"], step["truncated"]) == ("short", True)
        assert response["metricScores"][0]["judgeTrace"]["steps"][0]["truncated"] is False

    def test_when_listed_result_fits_preview_expect_content_unchanged(self) -> None:
        result = a_result()

        response = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert response["output"] == result.output
        assert response["outputTruncated"] is False
        assert response["trace"]["steps"][0]["truncated"] is False

    def test_when_result_trace_is_mapped_expect_complete_content_and_storage_flags(self) -> None:
        result = replace(a_result(), output="o" * 60_000, output_truncated=True)

        response = EvaluationRunRestMapper.to_evaluation_result_trace(result).to_dict()

        assert response["resultId"] == result.identifier
        assert response["output"] == "o" * 60_000
        assert response["outputTruncated"] is True
        assert response["trace"]["steps"][0]["input"] == '{"orderId": "ORD-123"}'
        assert response["metricTraces"][0]["metricId"] == "accuracy"
        assert response["metricTraces"][0]["trace"]["steps"][0]["metadata"] == {"role": "judge"}

    def test_when_result_trace_has_no_evidence_expect_only_output_fields(self) -> None:
        result = replace(an_errored_result(), output=None, trace=None)

        response = EvaluationRunRestMapper.to_evaluation_result_trace(result).to_dict()

        assert response == {
            "resultId": result.identifier,
            "output": None,
            "outputTruncated": False,
        }

    def test_when_result_is_listed_expect_target_and_judge_usage_totals(self) -> None:
        result = replace(a_result(), trace=an_enriched_trace())

        usage = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()["usage"]

        assert usage["target"] == {
            "modelCalls": 1,
            "promptTokens": 100,
            "completionTokens": 20,
            "totalTokens": 120,
            "cachedTokens": 5,
            "costUsd": 0.0004,
        }
        assert usage["judge"]["modelCalls"] == 1
        assert usage["judge"]["costUsd"] is None

    def test_when_result_has_target_trace_expect_efficiency_report(self) -> None:
        result = replace(a_result(), trace=an_enriched_trace())

        efficiency = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()["efficiency"]

        assert efficiency == {
            "modelCalls": 1,
            "toolCalls": 1,
            "redundantToolCalls": 0,
            "loopsDetected": 0,
            "totalTokens": 120,
            "costUsd": 0.0004,
            "latencyMs": 0,
            "ttftMs": 150,
        }

    def test_when_result_has_no_target_trace_expect_no_efficiency(self) -> None:
        result = replace(a_result(), trace=None)

        payload = EvaluationRunRestMapper.to_evaluation_result(result).to_dict()

        assert "efficiency" not in payload

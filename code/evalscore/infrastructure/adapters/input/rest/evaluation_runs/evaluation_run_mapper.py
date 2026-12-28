from enum import Enum
from typing import Any
from uuid import UUID

from avh_evalscore_server.models.evaluation_result import EvaluationResult as ApiEvaluationResult
from avh_evalscore_server.models.evaluation_result_list_response import EvaluationResultListResponse
from avh_evalscore_server.models.evaluation_result_trace import EvaluationResultTrace
from avh_evalscore_server.models.evaluation_run import EvaluationRun as ApiEvaluationRun
from avh_evalscore_server.models.evaluation_run_list_response import EvaluationRunListResponse
from avh_evalscore_server.models.pagination import Pagination
from avh_evalscore_server.models.schedule_evaluation_run_request import ScheduleEvaluationRunRequest

from evalscore.application.queries.evaluation_runs import (
    EvaluationResultPage,
    EvaluationResultSortBy,
    EvaluationRunPage,
    EvaluationRunSortBy,
    ListEvaluationCaseRunsQuery,
    ListEvaluationRunResultsQuery,
    ListEvaluationRunsQuery,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationMetricResult,
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import (
    EvaluationRun,
    EvaluationRunStatus,
    EvaluationRunSummary,
)
from evalscore.domain.model.prompts.prompt_reference import PromptRef
from evalscore.domain.model.traces.trace_efficiency import EfficiencyReport
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value, sort_order
from evalscore.infrastructure.adapters.input.rest.common.request_validation import invalid_request
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)
from evalscore.infrastructure.adapters.input.rest.prompts.prompt_mapper import PromptRestMapper
from evalscore.infrastructure.adapters.input.rest.traces.trace_mapper import TraceRestMapper

# Listings return bounded previews; the trace endpoint returns the complete content.
LISTING_PREVIEW_CHARS = 5000


class EvaluationRunRestMapper:
    """Map REST values for evaluation runs."""

    @staticmethod
    def to_prompt_override(request: ScheduleEvaluationRunRequest | None) -> PromptRef | None:
        if request is None:
            return None
        if request.prompt_ref is None:
            if "prompt_ref" in request.model_fields_set:
                raise invalid_request(("body", "promptRef"), "promptRef cannot be null")
            return None
        return PromptRestMapper.to_prompt_ref(request.prompt_ref)

    @staticmethod
    def to_list_evaluation_runs_query(
        evaluation_id: UUID,
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        status: str | Enum | None,
    ) -> ListEvaluationRunsQuery:
        return ListEvaluationRunsQuery(
            evaluation_id=evaluation_id,
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=_run_sort(sort_by),
            order=sort_order(order),
            status=_run_status(status),
        )

    @staticmethod
    def to_list_evaluation_case_runs_query(
        evaluation_id: UUID,
        case_id: UUID,
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        status: str | Enum | None,
    ) -> ListEvaluationCaseRunsQuery:
        return ListEvaluationCaseRunsQuery(
            evaluation_id=evaluation_id,
            case_id=case_id,
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=_run_sort(sort_by),
            order=sort_order(order),
            status=_run_status(status),
        )

    @staticmethod
    def to_list_evaluation_run_results_query(
        run_id: UUID,
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        passed: bool | None,
        status: str | Enum | None,
        case_id: UUID | None,
        min_score: float | None,
        max_score: float | None,
    ) -> ListEvaluationRunResultsQuery:
        if min_score is not None and max_score is not None and min_score > max_score:
            raise invalid_request(("query", "minScore"), "minScore cannot be greater than maxScore")
        return ListEvaluationRunResultsQuery(
            run_id=run_id,
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=EvaluationResultSortBy(
                enum_value(sort_by or EvaluationResultSortBy.CREATED_AT)
            ),
            order=sort_order(order),
            passed=passed,
            status=EvaluationResultStatus(enum_value(status)) if status else None,
            case_id=case_id,
            min_score=min_score,
            max_score=max_score,
        )

    @staticmethod
    def to_evaluation_run(run: EvaluationRun) -> ApiEvaluationRun:
        payload: dict[str, Any] = {
            "id": str(run.identifier),
            "evaluationId": str(run.evaluation_id),
            "executionMode": "IMPORTED" if run.trace_inputs else "ACTIVE",
            "traceBindings": [
                {"caseId": str(item.case_id), "traceId": str(item.imported_trace_id)}
                for item in run.trace_inputs
            ],
            "status": run.status.value,
            "snapshot": EvaluationRestMapper.to_evaluation(run.snapshot).to_dict(),
            "createdAt": run.created_at.isoformat(),
            "startedAt": run.started_at.isoformat() if run.started_at else None,
            "finishedAt": run.finished_at.isoformat() if run.finished_at else None,
            "error": run.error,
            "results": [
                EvaluationRunRestMapper.to_evaluation_result(result).to_dict()
                for result in run.results
            ],
        }
        if run.summary is not None:
            payload["summary"] = _summary(run.summary)
        if run.prompt_snapshot is not None:
            payload["promptSnapshot"] = PromptRestMapper.prompt_snapshot_to_api(run.prompt_snapshot)
        return ApiEvaluationRun.from_dict(payload)

    @staticmethod
    def to_evaluation_result(result: EvaluationResult) -> ApiEvaluationResult:
        # Measure before bounding, so truncated arguments cannot look like repeated calls.
        efficiency = result.efficiency
        result = result.bounded(LISTING_PREVIEW_CHARS)
        payload: dict[str, Any] = {
            "id": str(result.identifier),
            "caseId": str(result.case_id),
            "attempt": result.attempt,
            "status": result.status.value,
            "output": result.output,
            "outputTruncated": result.output_truncated,
            "score": result.score,
            "passed": result.passed,
            "reasoning": result.reasoning,
            "metricScores": [_metric_score(metric) for metric in result.metric_scores],
            "errorCode": result.error_code.value if result.error_code is not None else None,
            "errorMessage": result.error_message,
            "createdAt": result.created_at.isoformat(),
        }
        if result.trace is not None:
            payload["trace"] = TraceRestMapper.to_trace(result.trace)
        usage = result.usage
        payload["usage"] = {
            "target": TraceRestMapper.to_usage_totals(usage.target),
            "judge": TraceRestMapper.to_usage_totals(usage.judge),
        }
        if efficiency is not None:
            payload["efficiency"] = _efficiency(efficiency)
        if result.trajectory_check is not None:
            payload["trajectory"] = {
                "traceAvailable": result.trajectory_check.trace_available,
                "passed": result.trajectory_check.passed,
                "missingExpectedSteps": [
                    TraceRestMapper.to_step_expectation(step)
                    for step in result.trajectory_check.missing_expected_steps
                ],
                "encounteredForbiddenSteps": [
                    TraceRestMapper.to_step_expectation(step)
                    for step in result.trajectory_check.encountered_forbidden_steps
                ],
            }
        return ApiEvaluationResult.from_dict(payload)

    @staticmethod
    def to_evaluation_result_trace(result: EvaluationResult) -> EvaluationResultTrace:
        payload: dict[str, Any] = {
            "resultId": str(result.identifier),
            "output": result.output,
            "outputTruncated": result.output_truncated,
        }
        if result.trace is not None:
            payload["trace"] = TraceRestMapper.to_trace(result.trace)
        metric_traces = [
            {"metricId": metric.metric_id, "trace": TraceRestMapper.to_trace(metric.judge_trace)}
            for metric in result.metric_scores
            if metric.judge_trace is not None
        ]
        if metric_traces:
            payload["metricTraces"] = metric_traces
        return EvaluationResultTrace.from_dict(payload)

    @staticmethod
    def to_evaluation_run_page(page: EvaluationRunPage) -> EvaluationRunListResponse:
        return EvaluationRunListResponse(
            data=[EvaluationRunRestMapper.to_evaluation_run(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def to_evaluation_result_page(page: EvaluationResultPage) -> EvaluationResultListResponse:
        return EvaluationResultListResponse(
            data=[EvaluationRunRestMapper.to_evaluation_result(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )


def _metric_score(metric: EvaluationMetricResult) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "metricId": metric.metric_id,
        "kind": metric.kind.value,
        "status": metric.status.value,
        "score": metric.score,
        "passed": metric.passed,
        "reasoning": metric.reasoning,
        "judgeCostUsd": metric.judge_cost_usd,
    }
    if metric.judge_trace is not None:
        payload["judgeTrace"] = TraceRestMapper.to_trace(metric.judge_trace)
    if metric.error_code is not None:
        payload["errorCode"] = metric.error_code.value
        payload["errorMessage"] = metric.error_message
    if metric.decision_audit:
        payload["decisionAudit"] = [
            {
                "stepId": entry.step_id,
                "availableTools": list(entry.available_tools),
                "chosenAction": entry.chosen_action,
                "verdict": entry.verdict.value,
                "betterAlternative": entry.better_alternative,
                "reason": entry.reason,
            }
            for entry in metric.decision_audit
        ]
    return payload


def _run_sort(value: str | Enum | None) -> EvaluationRunSortBy:
    return EvaluationRunSortBy(enum_value(value or EvaluationRunSortBy.CREATED_AT))


def _run_status(value: str | Enum | None) -> EvaluationRunStatus | None:
    return EvaluationRunStatus(enum_value(value)) if value else None


def _summary(summary: EvaluationRunSummary) -> dict[str, int]:
    return {
        "total": summary.total,
        "passed": summary.passed,
        "failed": summary.failed,
        "errored": summary.errored,
    }


def _efficiency(report: EfficiencyReport) -> dict[str, Any]:
    return {
        "modelCalls": report.model_calls,
        "toolCalls": report.tool_calls,
        "redundantToolCalls": report.redundant_tool_calls,
        "loopsDetected": report.loops_detected,
        "totalTokens": report.total_tokens,
        "costUsd": report.cost_usd,
        "latencyMs": report.latency_ms,
        "ttftMs": report.ttft_ms,
    }

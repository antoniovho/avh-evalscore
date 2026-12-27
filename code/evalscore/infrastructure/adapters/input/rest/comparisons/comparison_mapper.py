from typing import Any
from uuid import UUID

from avh_evalscore_server.models.evaluation_baseline import (
    EvaluationBaseline as ApiEvaluationBaseline,
)
from avh_evalscore_server.models.gate_policy import GatePolicy as ApiGatePolicy
from avh_evalscore_server.models.gate_policy_request import GatePolicyRequest
from avh_evalscore_server.models.gate_verdict import GateVerdict as ApiGateVerdict
from avh_evalscore_server.models.run_comparison import RunComparison as ApiRunComparison
from avh_evalscore_server.models.set_evaluation_baseline_request import (
    SetEvaluationBaselineRequest,
)

from evalscore.application.commands.comparisons import (
    SetEvaluationBaselineCommand,
    SetGatePolicyCommand,
)
from evalscore.application.queries.comparisons import CompareEvaluationRunQuery
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate import GateCheck, GateVerdict
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.domain.model.comparisons.run_comparison import (
    CaseComparison,
    ComparedRun,
    MetricComparison,
    RunComparison,
)
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value
from evalscore.infrastructure.adapters.input.rest.experiments.experiment_mapper import (
    paired_comparison_to_api,
    summary_to_api,
)


class ComparisonRestMapper:
    @staticmethod
    def to_set_baseline_command(
        evaluation_id: UUID, request: SetEvaluationBaselineRequest
    ) -> SetEvaluationBaselineCommand:
        return SetEvaluationBaselineCommand(evaluation_id=evaluation_id, run_id=request.run_id)

    @staticmethod
    def to_set_gate_policy_command(
        evaluation_id: UUID, request: GatePolicyRequest
    ) -> SetGatePolicyCommand:
        return SetGatePolicyCommand(
            evaluation_id=evaluation_id,
            min_pass_rate=request.min_pass_rate,
            max_score_drop=request.max_score_drop,
            max_cost_increase=request.max_cost_increase,
            required_metrics=tuple(request.required_metrics or ()),
            error_policy=GateErrorPolicy(enum_value(request.error_policy or GateErrorPolicy.FAIL)),
        )

    @staticmethod
    def to_compare_query(run_id: UUID, baseline_run_id: UUID | None) -> CompareEvaluationRunQuery:
        return CompareEvaluationRunQuery(run_id=run_id, baseline_run_id=baseline_run_id)

    @staticmethod
    def to_baseline(baseline: EvaluationBaseline) -> ApiEvaluationBaseline:
        return ApiEvaluationBaseline(
            evaluationId=baseline.evaluation_id,
            runId=baseline.run_id,
            updatedAt=baseline.updated_at,
        )

    @staticmethod
    def to_gate_policy(policy: GatePolicy) -> ApiGatePolicy:
        return ApiGatePolicy.from_dict(
            {
                "evaluationId": str(policy.evaluation_id),
                "minPassRate": policy.min_pass_rate,
                "maxScoreDrop": policy.max_score_drop,
                "maxCostIncrease": policy.max_cost_increase,
                "requiredMetrics": list(policy.required_metrics),
                "errorPolicy": policy.error_policy.value,
                "updatedAt": policy.updated_at.isoformat(),
            }
        )

    @staticmethod
    def to_gate_verdict(verdict: GateVerdict) -> ApiGateVerdict:
        return ApiGateVerdict.from_dict(_verdict(verdict))

    @staticmethod
    def to_run_comparison(comparison: RunComparison) -> ApiRunComparison:
        summary = comparison.summary
        return ApiRunComparison.from_dict(
            {
                "runId": str(comparison.run_id),
                "baselineRunId": str(comparison.baseline_run_id),
                "summary": {
                    "baseline": _run_stats(summary.baseline),
                    "candidate": _run_stats(summary.candidate),
                    "passRateDelta": summary.pass_rate_delta,
                    "scoreDelta": summary.score_delta,
                    "costIncrease": summary.cost_increase,
                },
                "metrics": [_metric(metric) for metric in comparison.metrics],
                "cases": [_case(case) for case in comparison.cases],
                "regressions": comparison.regressions,
                "improvements": comparison.improvements,
                "significance": paired_comparison_to_api(comparison.significance),
                "gate": _verdict(comparison.gate) if comparison.gate is not None else None,
            }
        )


def _run_stats(run: ComparedRun) -> dict[str, Any]:
    statistics = run.statistics
    return {
        "runId": str(run.run_id),
        "attempts": summary_to_api(statistics.summary),
        "cases": len(statistics.cases),
        "passRate": statistics.pass_rate,
        "meanScore": statistics.mean_score,
        "totalCostUsd": statistics.total_cost_usd,
        "latencyMs": (
            {"p50": statistics.latency.p50, "p95": statistics.latency.p95}
            if statistics.latency is not None
            else None
        ),
    }


def _metric(metric: MetricComparison) -> dict[str, Any]:
    return {
        "metricId": metric.metric_id,
        "kind": metric.kind.value,
        "baselineMean": metric.baseline_mean,
        "candidateMean": metric.candidate_mean,
        "delta": metric.delta,
        "baselinePassRate": metric.baseline_pass_rate,
        "candidatePassRate": metric.candidate_pass_rate,
    }


def _case(case: CaseComparison) -> dict[str, Any]:
    return {
        "caseId": str(case.case_id),
        "baselineScore": case.baseline_score,
        "candidateScore": case.candidate_score,
        "delta": case.delta,
        "baselinePassRate": case.baseline_pass_rate,
        "candidatePassRate": case.candidate_pass_rate,
        "change": case.change.value,
    }


def _verdict(verdict: GateVerdict) -> dict[str, Any]:
    return {
        "runId": str(verdict.run_id),
        "baselineRunId": str(verdict.baseline_run_id) if verdict.baseline_run_id else None,
        "verdict": verdict.verdict.value,
        "checks": [_check(check) for check in verdict.checks],
    }


def _check(check: GateCheck) -> dict[str, Any]:
    return {
        "rule": check.rule.value,
        "metricId": check.metric_id,
        "status": check.status.value,
        "actual": check.actual,
        "limit": check.limit,
        "detail": check.detail,
    }

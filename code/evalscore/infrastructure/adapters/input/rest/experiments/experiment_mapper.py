from enum import Enum
from typing import Any
from uuid import UUID

from avh_evalscore_server.models.create_experiment_request import CreateExperimentRequest
from avh_evalscore_server.models.experiment import Experiment as ApiExperiment
from avh_evalscore_server.models.experiment_list_response import ExperimentListResponse
from avh_evalscore_server.models.leaderboard import Leaderboard as ApiLeaderboard
from avh_evalscore_server.models.pagination import Pagination

from evalscore.application.commands.experiments import (
    CreateExperimentCommand,
    ExperimentVariantCommand,
)
from evalscore.application.queries.experiments import (
    ExperimentPage,
    ExperimentSortBy,
    ListExperimentsQuery,
)
from evalscore.domain.model.analysis.statistics import PairedComparison
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunSummary
from evalscore.domain.model.experiments.experiment import Experiment
from evalscore.domain.model.experiments.leaderboard import Leaderboard, LeaderboardEntry
from evalscore.infrastructure.adapters.input.rest.common.api_value import enum_value, sort_order
from evalscore.infrastructure.adapters.input.rest.evaluations.evaluation_mapper import (
    EvaluationRestMapper,
)


class ExperimentRestMapper:
    """Map REST values for experiments and their leaderboards."""

    @staticmethod
    def to_create_experiment_command(request: CreateExperimentRequest) -> CreateExperimentCommand:
        return CreateExperimentCommand(
            name=request.name,
            description=request.description,
            evaluation_id=request.evaluation_id,
            variants=tuple(
                ExperimentVariantCommand(
                    name=variant.name,
                    target=EvaluationRestMapper._target_from_api(variant.target),
                )
                for variant in request.variants
            ),
            baseline_variant=request.baseline_variant,
            repetitions=request.repetitions,
            arena_criteria=request.arena.criteria if request.arena is not None else None,
        )

    @staticmethod
    def to_list_experiments_query(
        offset: int | None,
        limit: int | None,
        order: str | Enum | None,
        sort_by: str | Enum | None,
        evaluation_id: UUID | None,
    ) -> ListExperimentsQuery:
        return ListExperimentsQuery(
            offset=0 if offset is None else offset,
            limit=20 if limit is None else limit,
            sort_by=ExperimentSortBy(enum_value(sort_by or ExperimentSortBy.CREATED_AT)),
            order=sort_order(order),
            evaluation_id=evaluation_id,
        )

    @staticmethod
    def to_experiment(experiment: Experiment) -> ApiExperiment:
        return ApiExperiment.from_dict(
            {
                "id": str(experiment.identifier),
                "name": experiment.name,
                "description": experiment.description,
                "evaluationId": str(experiment.evaluation_id),
                "variants": [
                    {
                        "name": variant.name,
                        "target": EvaluationRestMapper._target_to_api(variant.target),
                        "runId": str(variant.run_id),
                        "runStatus": variant.run_status.value,
                    }
                    for variant in experiment.variants
                ],
                "baselineVariant": experiment.baseline_variant,
                "repetitions": experiment.repetitions,
                "status": experiment.status.value,
                "arena": (
                    {"criteria": experiment.arena_criteria}
                    if experiment.arena_criteria is not None
                    else None
                ),
                "arenaStatus": experiment.arena_status.value,
                "arenaError": experiment.arena_error,
                "createdAt": experiment.created_at.isoformat(),
                "updatedAt": experiment.updated_at.isoformat(),
            }
        )

    @staticmethod
    def to_experiment_page(page: ExperimentPage) -> ExperimentListResponse:
        return ExperimentListResponse(
            data=[ExperimentRestMapper.to_experiment(item) for item in page.data],
            pagination=Pagination(offset=page.offset, limit=page.limit, total=page.total),
        )

    @staticmethod
    def to_leaderboard(leaderboard: Leaderboard) -> ApiLeaderboard:
        return ApiLeaderboard.from_dict(
            {
                "experimentId": str(leaderboard.experiment_id),
                "evaluationId": str(leaderboard.evaluation_id),
                "baselineVariant": leaderboard.baseline_variant,
                "k": leaderboard.k,
                "ratingSource": leaderboard.rating_source.value,
                "confidenceLevel": leaderboard.confidence_level,
                "bootstrapResamples": leaderboard.bootstrap_resamples,
                "entries": [_entry(entry) for entry in leaderboard.entries],
            }
        )


def summary_to_api(summary: EvaluationRunSummary) -> dict[str, int]:
    return {
        "total": summary.total,
        "passed": summary.passed,
        "failed": summary.failed,
        "errored": summary.errored,
    }


def paired_comparison_to_api(comparison: PairedComparison) -> dict[str, Any]:
    return {
        "scoreDelta": comparison.score_delta,
        "lower": comparison.lower,
        "upper": comparison.upper,
        "pValue": comparison.p_value,
        "significant": comparison.significant,
        "sharedCases": comparison.shared_cases,
    }


def _entry(entry: LeaderboardEntry) -> dict[str, Any]:
    return {
        "variant": entry.variant,
        "runId": str(entry.run_id),
        "runStatus": entry.run_status.value,
        "rank": entry.rank,
        "attempts": summary_to_api(entry.attempts),
        "passRate": entry.pass_rate,
        "score": (
            {"mean": entry.score.mean, "lower": entry.score.lower, "upper": entry.score.upper}
            if entry.score is not None
            else None
        ),
        "metrics": [
            {
                "metricId": metric.metric_id,
                "kind": metric.kind.value,
                "mean": metric.estimate.mean,
                "lower": metric.estimate.lower,
                "upper": metric.estimate.upper,
                "passRate": metric.pass_rate,
            }
            for metric in entry.metrics
        ],
        "passAtK": entry.pass_at_k,
        "passHatK": entry.pass_hat_k,
        "meanCostUsd": entry.mean_cost_usd,
        "totalCostUsd": entry.total_cost_usd,
        "latencyMs": (
            {"p50": entry.latency.p50, "p95": entry.latency.p95}
            if entry.latency is not None
            else None
        ),
        "elo": entry.elo,
        "wins": entry.wins,
        "losses": entry.losses,
        "ties": entry.ties,
        "pareto": entry.pareto,
        "comparison": (
            paired_comparison_to_api(entry.comparison) if entry.comparison is not None else None
        ),
        "toolConfusion": [
            {"expected": item.expected, "chosen": item.chosen, "count": item.count}
            for item in entry.tool_confusion
        ],
    }

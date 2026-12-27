import pytest

from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.experiments.experiment import ArenaMatch, ArenaStatus
from evalscore.domain.model.experiments.leaderboard import (
    RatingSource,
    ToolConfusion,
    build_leaderboard,
)
from tests.mothers.experiments import (
    CASE_A,
    CASE_B,
    a_failed_attempt,
    a_scored_result,
    a_variant,
    an_experiment,
)


def _results(*scores: float) -> list:
    return [
        a_scored_result(score, case_id=case_id, attempt=attempt)
        for case_id, pair in zip((CASE_A, CASE_B), (scores[:2], scores[2:]), strict=True)
        for attempt, score in enumerate(pair, start=1)
    ]


class TestBuildLeaderboard:
    @pytest.mark.parametrize("expected", [{}, {CASE_A: ()}])
    def test_when_no_tool_was_expected_expect_extra_calls_reported(self, expected) -> None:
        results = {"base": [a_scored_result(1, tools=("unexpected",))]}
        entry = build_leaderboard(an_experiment(), results, expected).entries[0]
        assert entry.tool_confusion == (ToolConfusion(None, "unexpected", 1),)

    def test_when_a_variant_scores_higher_expect_it_ranked_first_with_rating(self) -> None:
        experiment = an_experiment()
        results = {"base": _results(0.4, 0.6, 0.2, 0.4), "fast": _results(0.9, 1.0, 0.8, 0.9)}

        leaderboard = build_leaderboard(experiment, results, {})

        first, second = leaderboard.entries
        assert (first.variant, first.rank, second.variant, second.rank) == ("fast", 1, "base", 2)
        assert leaderboard.rating_source is RatingSource.SCORE
        assert (leaderboard.k, leaderboard.confidence_level, leaderboard.bootstrap_resamples) == (
            2,
            0.95,
            1000,
        )
        assert first.elo > second.elo
        assert (first.wins, first.losses, first.ties) == (2, 0, 0)
        assert (second.wins, second.losses, second.ties) == (0, 2, 0)

    def test_when_variant_is_compared_expect_paired_delta_against_baseline(self) -> None:
        experiment = an_experiment()
        results = {"base": _results(0.4, 0.6, 0.2, 0.4), "fast": _results(0.9, 1.0, 0.8, 0.9)}

        entries = {
            entry.variant: entry for entry in build_leaderboard(experiment, results, {}).entries
        }

        assert entries["base"].comparison is None
        assert entries["fast"].comparison.score_delta == pytest.approx(0.5)
        assert entries["fast"].comparison.shared_cases == 2
        assert entries["fast"].comparison.significant

    def test_when_scores_are_computed_expect_pass_metrics_and_intervals(self) -> None:
        experiment = an_experiment()
        results = {"base": _results(0.4, 0.6, 0.2, 0.4), "fast": _results(0.9, 1.0, 0.8, 0.9)}

        base = next(
            entry
            for entry in build_leaderboard(experiment, results, {}).entries
            if entry.variant == "base"
        )

        assert base.attempts.total == 4
        assert (base.attempts.passed, base.attempts.failed, base.attempts.errored) == (1, 3, 0)
        assert base.pass_rate == pytest.approx(0.25)
        assert base.score.mean == pytest.approx(0.4)
        assert base.score.lower <= base.score.mean <= base.score.upper
        assert base.pass_at_k == pytest.approx(0.5)
        assert base.pass_hat_k == pytest.approx(0.0)
        assert [metric.metric_id for metric in base.metrics] == ["accuracy"]
        assert base.metrics[0].estimate.mean == pytest.approx(0.4)

    def test_when_a_run_did_not_complete_expect_no_statistics_and_last_rank(self) -> None:
        experiment = an_experiment(
            a_variant("base"),
            a_variant("fast", EvaluationRunStatus.FAILED),
            a_variant("smart"),
        )
        results = {"base": _results(0.4, 0.6, 0.2, 0.4), "smart": _results(0.9, 1.0, 0.8, 0.9)}

        entries = build_leaderboard(experiment, results, {}).entries

        assert [entry.variant for entry in entries] == ["smart", "base", "fast"]
        failed = entries[-1]
        assert (failed.attempts.total, failed.score, failed.elo, failed.pareto) == (
            0,
            None,
            None,
            False,
        )
        assert failed.run_status is EvaluationRunStatus.FAILED

    def test_when_the_baseline_has_no_statistics_expect_no_comparisons(self) -> None:
        experiment = an_experiment(a_variant("base", EvaluationRunStatus.FAILED), a_variant("fast"))

        entries = build_leaderboard(experiment, {"fast": _results(0.9, 1.0, 0.8, 0.9)}, {}).entries

        assert all(entry.comparison is None for entry in entries)
        assert entries[0].elo is None

    def test_when_the_arena_completed_expect_ratings_from_judge_preferences(self) -> None:
        experiment = an_experiment(
            arena_criteria="Prefer concise",
            arena_status=ArenaStatus.COMPLETED,
            arena_matches=(
                ArenaMatch(case_id=CASE_A, contestants=("base", "fast"), winner="base"),
                ArenaMatch(case_id=CASE_B, contestants=("base", "fast"), winner="base"),
            ),
        )
        results = {"base": _results(0.4, 0.6, 0.2, 0.4), "fast": _results(0.9, 1.0, 0.8, 0.9)}

        leaderboard = build_leaderboard(experiment, results, {})

        assert leaderboard.rating_source is RatingSource.ARENA
        assert leaderboard.entries[0].variant == "base"
        assert (leaderboard.entries[0].wins, leaderboard.entries[0].losses) == (2, 0)

    def test_when_case_scores_are_equal_expect_ties_and_equal_ratings(self) -> None:
        experiment = an_experiment()
        results = {"base": _results(0.5, 0.5, 0.5, 0.5), "fast": _results(0.5, 0.5, 0.5, 0.5)}

        entries = build_leaderboard(experiment, results, {}).entries

        assert [entry.ties for entry in entries] == [2, 2]
        assert entries[0].elo == pytest.approx(entries[1].elo)
        assert [entry.variant for entry in entries] == ["base", "fast"]

    def test_when_cheaper_variant_scores_lower_expect_both_on_pareto_front(self) -> None:
        experiment = an_experiment(a_variant("base"), a_variant("fast"), a_variant("smart"))
        results = {
            "base": [a_scored_result(0.6, cost_usd=0.01)],
            "fast": [a_scored_result(0.5, cost_usd=0.02)],
            "smart": [a_scored_result(0.9, cost_usd=0.05)],
        }

        entries = {
            entry.variant: entry for entry in build_leaderboard(experiment, results, {}).entries
        }

        assert {name for name, entry in entries.items() if entry.pareto} == {"base", "smart"}
        assert entries["smart"].total_cost_usd == pytest.approx(0.05)

    def test_when_cases_expect_tools_expect_positional_confusion_counts(self) -> None:
        experiment = an_experiment()
        results = {
            "base": [
                a_scored_result(0.9, attempt=1, tools=("get_order", "notify_customer")),
                a_scored_result(0.4, attempt=2, tools=("search_orders",)),
            ],
            "fast": [a_failed_attempt()],
        }

        entries = {
            entry.variant: entry
            for entry in build_leaderboard(
                experiment, results, {CASE_A: ("get_order", "notify_customer")}
            ).entries
        }

        assert entries["base"].tool_confusion == (
            ToolConfusion(expected="get_order", chosen="get_order", count=1),
            ToolConfusion(expected="get_order", chosen="search_orders", count=1),
            ToolConfusion(expected="notify_customer", chosen=None, count=1),
            ToolConfusion(expected="notify_customer", chosen="notify_customer", count=1),
        )
        assert entries["fast"].tool_confusion == ()

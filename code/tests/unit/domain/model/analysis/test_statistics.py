from random import Random

import pytest

from evalscore.domain.model.analysis.statistics import (
    Duel,
    ParetoPoint,
    bootstrap_estimate,
    bradley_terry_elo,
    compare_case_scores,
    paired_comparison,
    pareto_optimal,
    pass_at_k,
    pass_hat_k,
    percentile,
)


class TestPercentile:
    @pytest.mark.parametrize(("fraction", "expected"), [(0.0, 1.0), (0.5, 2.5), (0.95, 3.85)])
    def test_when_between_samples_expect_linear_interpolation(self, fraction, expected) -> None:
        assert percentile([4.0, 1.0, 3.0, 2.0], fraction) == pytest.approx(expected)


class TestBootstrapEstimate:
    def test_when_seeded_expect_reproducible_interval_around_the_mean(self) -> None:
        values = [0.2, 0.4, 0.6, 0.8, 1.0]

        first = bootstrap_estimate(values, Random("seed"))
        second = bootstrap_estimate(values, Random("seed"))

        assert first == second
        assert first.mean == pytest.approx(0.6)
        assert first.lower < first.mean < first.upper

    def test_when_values_are_constant_expect_degenerate_interval(self) -> None:
        estimate = bootstrap_estimate([0.7, 0.7, 0.7], Random("seed"))

        assert (estimate.lower, estimate.upper) == pytest.approx((0.7, 0.7))


class TestPairedComparison:
    def test_when_every_delta_is_positive_expect_significant_improvement(self) -> None:
        comparison = paired_comparison([0.1, 0.2, 0.15, 0.3], Random("seed"))

        assert comparison.score_delta == pytest.approx(0.1875)
        assert comparison.lower > 0
        assert comparison.p_value == 0.0
        assert comparison.significant
        assert comparison.shared_cases == 4

    def test_when_deltas_straddle_zero_expect_not_significant(self) -> None:
        comparison = paired_comparison([0.3, -0.3, 0.2, -0.2], Random("seed"))

        assert not comparison.significant
        assert comparison.lower < 0 < comparison.upper
        assert comparison.p_value > 0.05

    def test_when_no_cases_are_shared_expect_unavailable_comparison(self) -> None:
        comparison = compare_case_scores({"a": 1.0}, {"b": 0.5}, Random("seed"))

        assert comparison.score_delta is None
        assert comparison.p_value is None
        assert not comparison.significant
        assert comparison.shared_cases == 0

    def test_when_cases_are_shared_expect_candidate_minus_baseline(self) -> None:
        comparison = compare_case_scores(
            {"a": 0.9, "b": 0.6, "c": 1.0}, {"a": 0.5, "b": 0.6}, Random("seed")
        )

        assert comparison.score_delta == pytest.approx(0.2)
        assert comparison.shared_cases == 2


class TestPassAtK:
    @pytest.mark.parametrize(
        ("attempts", "passes", "k", "expected"),
        [(5, 1, 3, 0.6), (5, 0, 3, 0.0), (3, 2, 2, 1.0), (2, 1, 5, 1.0)],
    )
    def test_when_sampling_k_attempts_expect_probability_of_any_pass(
        self, attempts, passes, k, expected
    ) -> None:
        assert pass_at_k(attempts, passes, k) == pytest.approx(expected)

    @pytest.mark.parametrize(
        ("attempts", "passes", "k", "expected"),
        [(5, 4, 3, 0.4), (5, 5, 3, 1.0), (3, 2, 3, 0.0), (2, 1, 5, 0.0)],
    )
    def test_when_sampling_k_attempts_expect_probability_of_all_passing(
        self, attempts, passes, k, expected
    ) -> None:
        assert pass_hat_k(attempts, passes, k) == pytest.approx(expected)


class TestBradleyTerryElo:
    def test_when_one_player_dominates_expect_ordered_ratings_centred_on_1000(self) -> None:
        duels = [Duel("a", "b", "a")] * 5 + [Duel("b", "c", "b")] * 3 + [Duel("a", "c", None)]

        ratings = bradley_terry_elo(["a", "b", "c"], duels)

        assert ratings["a"] > ratings["b"] > ratings["c"]
        assert sum(ratings.values()) / 3 == pytest.approx(1000.0)

    def test_when_every_duel_is_a_tie_expect_equal_ratings(self) -> None:
        ratings = bradley_terry_elo(["a", "b"], [Duel("a", "b", None)] * 4)

        assert ratings["a"] == pytest.approx(ratings["b"])

    def test_when_a_player_never_loses_expect_finite_rating(self) -> None:
        ratings = bradley_terry_elo(["a", "b"], [Duel("a", "b", "a")] * 10)

        assert 1000.0 < ratings["a"] < 2000.0


class TestParetoOptimal:
    def test_when_a_point_is_dominated_expect_it_excluded(self) -> None:
        frontier = pareto_optimal(
            {
                "accurate": ParetoPoint(score=0.9, cost=1.0, latency=200.0),
                "cheap": ParetoPoint(score=0.7, cost=0.5, latency=300.0),
                "worse": ParetoPoint(score=0.8, cost=2.0, latency=400.0),
            }
        )

        assert frontier == {"accurate", "cheap"}

    def test_when_dimensions_are_unknown_expect_only_shared_ones_compared(self) -> None:
        frontier = pareto_optimal(
            {
                "priced": ParetoPoint(score=0.8, cost=1.0, latency=None),
                "unpriced": ParetoPoint(score=0.9, cost=None, latency=None),
            }
        )

        assert frontier == {"unpriced"}

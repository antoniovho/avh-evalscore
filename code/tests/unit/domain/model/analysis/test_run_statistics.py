import pytest

from evalscore.domain.model.analysis.run_statistics import RunStatistics
from tests.mothers.experiments import CASE_A, CASE_B, a_failed_attempt, a_scored_result


class TestRunStatistics:
    def test_when_cases_have_several_attempts_expect_case_weighted_score(self) -> None:
        results = [
            a_scored_result(1.0, case_id=CASE_A, attempt=1),
            a_scored_result(0.6, case_id=CASE_A, attempt=2),
            a_scored_result(0.2, case_id=CASE_B, attempt=1),
        ]

        stats = RunStatistics.from_results(results)

        assert stats.case_scores() == pytest.approx({CASE_A: 0.8, CASE_B: 0.2})
        assert stats.mean_score == pytest.approx(0.5)
        assert stats.pass_rate == pytest.approx(2 / 3)

    def test_when_an_attempt_errors_expect_it_unpassed_and_unscored(self) -> None:
        results = [a_scored_result(0.9, attempt=1), a_failed_attempt(attempt=2)]

        stats = RunStatistics.from_results(results)

        assert stats.cases[CASE_A].attempts == 2
        assert stats.cases[CASE_A].passed == 1
        assert stats.mean_score == pytest.approx(0.9)
        assert stats.pass_rate == pytest.approx(0.5)
        assert stats.summary.errored == 1

    def test_when_errors_are_excluded_expect_them_ignored(self) -> None:
        results = [a_scored_result(0.9, attempt=1), a_failed_attempt(attempt=2)]

        stats = RunStatistics.from_results(results, exclude_errors=True)

        assert stats.summary.total == 1
        assert stats.pass_rate == 1.0

    def test_when_only_errors_exist_expect_no_scores(self) -> None:
        stats = RunStatistics.from_results([a_failed_attempt()])

        assert stats.mean_score is None
        assert stats.pass_rate == 0.0
        assert stats.metrics["accuracy"].mean is None
        assert stats.metrics["accuracy"].pass_rate is None

    def test_when_traces_report_cost_and_latency_expect_aggregates(self) -> None:
        results = [
            a_scored_result(0.9, attempt=1, cost_usd=0.01, latency_ms=100),
            a_scored_result(0.8, attempt=2, cost_usd=0.03, latency_ms=300),
            a_scored_result(0.7, attempt=3),
        ]

        stats = RunStatistics.from_results(results)

        assert stats.total_cost_usd == pytest.approx(0.04)
        assert stats.mean_cost_usd == pytest.approx(0.02)
        assert (stats.latency.p50, stats.latency.p95) == pytest.approx((200.0, 290.0))

    def test_when_no_trace_reports_cost_expect_unknown_cost_and_latency(self) -> None:
        stats = RunStatistics.from_results([a_scored_result(0.9)])

        assert stats.total_cost_usd is None
        assert stats.mean_cost_usd is None
        assert stats.latency is None

    def test_when_metrics_are_scored_expect_case_means_and_pass_rate(self) -> None:
        results = [
            a_scored_result(1.0, case_id=CASE_A, attempt=1),
            a_scored_result(0.2, case_id=CASE_A, attempt=2),
            a_scored_result(0.9, case_id=CASE_B),
        ]

        metric = RunStatistics.from_results(results).metrics["accuracy"]

        assert metric.case_scores == pytest.approx({CASE_A: 0.6, CASE_B: 0.9})
        assert metric.mean == pytest.approx(0.75)
        assert metric.pass_rate == pytest.approx(2 / 3)

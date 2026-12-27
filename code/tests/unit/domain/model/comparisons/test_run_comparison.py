from uuid import UUID

import pytest

from evalscore.domain.model.comparisons.run_comparison import CaseChange, compare_runs
from tests.mothers.experiments import CASE_A, CASE_B, RUN_IDS, a_failed_attempt, a_scored_result


class TestRunComparison:
    def test_when_runs_differ_expect_deltas_and_cases_ordered_by_change(self) -> None:
        added, removed = UUID(int=101), UUID(int=102)
        baseline = [
            a_scored_result(0.9, case_id=CASE_A, cost_usd=0.1),
            a_scored_result(0.2, case_id=CASE_B, cost_usd=0.1),
            a_scored_result(0.5, case_id=removed, cost_usd=0.1),
        ]
        candidate = [
            a_scored_result(0.2, case_id=CASE_A, cost_usd=0.2),
            a_scored_result(0.9, case_id=CASE_B, cost_usd=0.2),
            a_scored_result(0.8, case_id=added, cost_usd=0.2),
        ]

        comparison = compare_runs(RUN_IDS["fast"], candidate, RUN_IDS["base"], baseline)

        assert (comparison.regressions, comparison.improvements) == (1, 1)
        assert [case.change for case in comparison.cases] == [
            CaseChange.REGRESSION,
            CaseChange.IMPROVEMENT,
            CaseChange.REMOVED,
            CaseChange.ADDED,
        ]
        assert comparison.summary.score_delta == pytest.approx(0.1)
        assert comparison.summary.pass_rate_delta == 0
        assert comparison.summary.cost_increase == pytest.approx(1)
        assert comparison.metrics[0].delta == pytest.approx(0.1)
        assert comparison.significance.shared_cases == 2
        assert comparison.significance.score_delta == pytest.approx(0)
        assert comparison == compare_runs(
            RUN_IDS["fast"], candidate[::-1], RUN_IDS["base"], baseline[::-1]
        )

    def test_when_score_change_is_small_but_pass_rate_drops_expect_regression(self) -> None:
        comparison = compare_runs(
            RUN_IDS["fast"],
            [a_scored_result(0.499)],
            RUN_IDS["base"],
            [a_scored_result(0.5)],
        )
        assert comparison.cases[0].change is CaseChange.REGRESSION

    def test_when_candidate_errors_expect_unscored_regression(self) -> None:
        comparison = compare_runs(
            RUN_IDS["fast"], [a_failed_attempt()], RUN_IDS["base"], [a_scored_result(1)]
        )
        assert comparison.cases[0].change is CaseChange.REGRESSION
        assert comparison.summary.score_delta is None
        assert comparison.significance.shared_cases == 0
        assert comparison.significance.p_value is None

    def test_when_same_run_is_compared_expect_zero_delta_and_no_changes(self) -> None:
        results = [a_scored_result(0.8), a_scored_result(0.3, case_id=CASE_B)]
        comparison = compare_runs(RUN_IDS["base"], results, RUN_IDS["base"], results)

        assert comparison.summary.score_delta == 0
        assert comparison.significance.p_value == 1
        assert not comparison.significance.significant
        assert all(case.change is CaseChange.UNCHANGED for case in comparison.cases)

from dataclasses import replace

import pytest

from evalscore.domain.model.evaluation_runs.evaluation_result import TrajectoryCheck
from evalscore.domain.model.evaluation_runs.trajectory_checker import check_trajectory
from evalscore.domain.model.evaluations.evaluation_case import TrajectoryStepExpectation
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStepKind
from tests.mothers.evaluations import a_trace, a_trajectory_case

FETCH = TrajectoryStepExpectation(TraceStepKind.TOOL, "get_order")
DELEGATE = TrajectoryStepExpectation(TraceStepKind.AGENT, "billing")
REPLY = TrajectoryStepExpectation(TraceStepKind.MODEL, "reply")


class TestTrajectoryChecker:
    def test_when_trace_is_absent_expect_explicit_unavailable_verdict(self) -> None:
        evaluation_case = a_trajectory_case()

        check = check_trajectory(evaluation_case, None)

        assert check == TrajectoryCheck(trace_available=False, passed=False)

    @pytest.mark.parametrize(
        ("strict_order", "expected_steps", "actual_steps", "missing"),
        [
            (True, (FETCH, DELEGATE), (FETCH, DELEGATE), ()),
            (True, (FETCH, DELEGATE), (REPLY, FETCH, REPLY, DELEGATE, REPLY), ()),
            (True, (FETCH, DELEGATE), (DELEGATE, FETCH), (DELEGATE,)),
            (False, (FETCH, DELEGATE), (DELEGATE, FETCH), ()),
            (True, (FETCH, FETCH), (FETCH,), (FETCH,)),
            (True, (FETCH, FETCH), (FETCH, FETCH), ()),
            (True, (FETCH, DELEGATE, DELEGATE), (FETCH, DELEGATE), (DELEGATE,)),
            (False, (FETCH, FETCH), (FETCH,), ()),
            (False, (FETCH, DELEGATE), (FETCH,), (DELEGATE,)),
            (True, (FETCH, DELEGATE), (REPLY,), (FETCH, DELEGATE)),
            (True, (FETCH,), (replace(FETCH, kind=TraceStepKind.AGENT),), (FETCH,)),
            (False, (FETCH,), (replace(FETCH, name="another_tool"),), (FETCH,)),
            (True, (FETCH,), (), (FETCH,)),
        ],
        ids=[
            "ordered-match",
            "ordered-subsequence",
            "wrong-order",
            "unordered-match",
            "ordered-duplicates-require-occurrences",
            "ordered-duplicate-occurrences",
            "later-occurrences-cannot-be-reused",
            "unordered-duplicates-require-presence",
            "unordered-missing-step",
            "all-steps-missing",
            "wrong-kind",
            "wrong-name",
            "empty-available-trace",
        ],
    )
    def test_when_steps_are_compared_expect_exact_missing_evidence(
        self, strict_order, expected_steps, actual_steps, missing
    ) -> None:
        evaluation_case = replace(
            a_trajectory_case(),
            expected_steps=expected_steps,
            forbidden_steps=(),
            strict_order=strict_order,
        )
        trace = _a_trace_with_steps(actual_steps)

        check = check_trajectory(evaluation_case, trace)

        assert check == TrajectoryCheck(
            trace_available=True,
            passed=not missing,
            missing_expected_steps=missing,
        )

    @pytest.mark.parametrize(
        ("actual_steps", "forbidden"),
        [
            ((FETCH,), ()),
            ((FETCH, DELEGATE), (DELEGATE,)),
            ((REPLY, FETCH, DELEGATE), (DELEGATE, REPLY)),
            ((FETCH, replace(DELEGATE, kind=TraceStepKind.TOOL)), ()),
            ((FETCH, replace(DELEGATE, name="another_agent")), ()),
        ],
        ids=["none", "one", "declaration-order", "different-kind", "different-name"],
    )
    def test_when_forbidden_steps_are_checked_expect_exact_matching_evidence(
        self, actual_steps, forbidden
    ) -> None:
        evaluation_case = replace(a_trajectory_case(), forbidden_steps=(DELEGATE, REPLY))
        trace = _a_trace_with_steps(actual_steps)

        check = check_trajectory(evaluation_case, trace)

        assert check == TrajectoryCheck(
            trace_available=True,
            passed=not forbidden,
            encountered_forbidden_steps=forbidden,
        )

    def test_when_only_forbidden_steps_are_defined_expect_empty_trace_to_pass(self) -> None:
        evaluation_case = replace(a_trajectory_case(), expected_steps=())
        trace = EvaluationTrace(steps=())

        check = check_trajectory(evaluation_case, trace)

        assert check == TrajectoryCheck(trace_available=True, passed=True)


def _a_trace_with_steps(steps: tuple[TrajectoryStepExpectation, ...]) -> EvaluationTrace:
    template = a_trace().steps[0]
    return EvaluationTrace(
        steps=tuple(replace(template, kind=step.kind, name=step.name) for step in steps)
    )

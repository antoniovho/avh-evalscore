from evalscore.domain.model.evaluation_runs.evaluation_result import (
    TrajectoryCheck,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStep


def check_trajectory(
    evaluation_case: EvaluationCase, trace: EvaluationTrace | None
) -> TrajectoryCheck:
    """Compare a trajectory case's declared constraints against target trace evidence."""
    if trace is None:
        return TrajectoryCheck(trace_available=False, passed=False)
    expected_steps = evaluation_case.expected_steps
    if evaluation_case.strict_order:
        missing_steps = _missing_ordered_steps(expected_steps, trace.steps)
    else:
        missing_steps = tuple(
            expected_step
            for expected_step in expected_steps
            if not any(_steps_match(expected_step, actual_step) for actual_step in trace.steps)
        )
    encountered_forbidden_steps = tuple(
        forbidden_step
        for forbidden_step in evaluation_case.forbidden_steps
        if any(_steps_match(forbidden_step, actual_step) for actual_step in trace.steps)
    )
    return TrajectoryCheck(
        trace_available=True,
        passed=not missing_steps and not encountered_forbidden_steps,
        missing_expected_steps=missing_steps,
        encountered_forbidden_steps=encountered_forbidden_steps,
    )


def _missing_ordered_steps(
    expected_steps: tuple[TrajectoryStepExpectation, ...], actual_steps: tuple[TraceStep, ...]
) -> tuple[TrajectoryStepExpectation, ...]:
    """Return expected steps that cannot be matched as an ordered trace subsequence."""
    actual_index = 0
    missing_steps: list[TrajectoryStepExpectation] = []
    for expected_step in expected_steps:
        while actual_index < len(actual_steps) and not _steps_match(
            expected_step, actual_steps[actual_index]
        ):
            actual_index += 1
        if actual_index == len(actual_steps):
            missing_steps.append(expected_step)
        else:
            actual_index += 1
    return tuple(missing_steps)


def _steps_match(expected_step: TrajectoryStepExpectation, actual_step: TraceStep) -> bool:
    """Match trajectory evidence by the normalized step kind and name."""
    return expected_step.kind is actual_step.kind and expected_step.name == actual_step.name

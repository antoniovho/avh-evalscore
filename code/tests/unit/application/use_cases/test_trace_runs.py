import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from evalscore.application.commands.traces import ScheduleTraceRunCommand, TraceCaseBinding
from evalscore.application.services.trace_replay import TraceReplay
from evalscore.application.use_cases.traces.schedule_trace_run_use_case import (
    ScheduleTraceRunUseCase,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.target_invocation_error import TargetInvocationError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.evaluation_trace import TraceStepStatus
from tests.mothers.evaluations import NOW, a_trajectory_case, an_evaluation
from tests.mothers.imported_traces import an_imported_trace


@pytest.fixture
def setup():
    evaluation, case, trace = an_evaluation(), a_trajectory_case(), an_imported_trace()
    evaluations, runs, traces = AsyncMock(), AsyncMock(), AsyncMock()
    evaluations.find_by_id.return_value = replace(evaluation, repetitions=3)
    evaluations.list_cases.return_value = [case]
    traces.find_by_id.return_value = trace
    runs.save.side_effect = lambda run: run
    use_case = ScheduleTraceRunUseCase(
        evaluations, runs, traces, Mock(now=lambda: NOW), Mock(new=uuid4)
    )
    command = ScheduleTraceRunCommand(
        evaluation.identifier, (TraceCaseBinding(case.identifier, trace.identifier),)
    )
    return use_case, command, evaluations, traces, runs, case


async def test_trace_run_pins_one_attempt_and_evidence_without_prompt_resolution(setup):
    use_case, command, _, traces, _, case = setup
    run = await use_case.execute(command)
    assert run.snapshot.repetitions == 1
    assert run.prompt_snapshot is None
    assert run.case_snapshot == (case,)
    traces.find_by_id.return_value = None
    invocation = await TraceReplay(run.trace_inputs).invoke(run.snapshot, case, asyncio.Event())
    assert invocation.output == "hello"
    assert invocation.trace.usage_totals().total_tokens == 5


@pytest.mark.parametrize("missing", ["evaluation", "case", "trace"])
async def test_missing_references_do_not_schedule_partial_runs(setup, missing):
    use_case, command, evaluations, traces, runs, _ = setup
    if missing == "evaluation":
        evaluations.find_by_id.return_value = None
    elif missing == "case":
        evaluations.list_cases.return_value = []
    else:
        traces.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        await use_case.execute(command)
    runs.save.assert_not_called()


@pytest.mark.parametrize("count", [0, 2, 101])
async def test_invalid_binding_count_or_duplicates_rejected(setup, count):
    use_case, command, _, _, runs, _ = setup
    with pytest.raises(ValidationError):
        await use_case.execute(replace(command, bindings=command.bindings * count))
    runs.save.assert_not_called()


async def test_failed_external_execution_is_an_error_not_an_invented_answer(setup):
    use_case, command, _, traces, _, case = setup
    trace = traces.find_by_id.return_value
    step = replace(trace.trace.steps[0], status=TraceStepStatus.ERROR)
    traces.find_by_id.return_value = replace(trace, trace=replace(trace.trace, steps=(step,)))
    run = await use_case.execute(command)
    with pytest.raises(TargetInvocationError):
        await TraceReplay(run.trace_inputs).invoke(run.snapshot, case, asyncio.Event())


async def test_empty_external_output_is_not_scored_as_an_answer(setup):
    use_case, command, _, traces, _, case = setup
    traces.find_by_id.return_value = replace(traces.find_by_id.return_value, output="")
    run = await use_case.execute(command)
    with pytest.raises(TargetInvocationError, match="no textual response"):
        await TraceReplay(run.trace_inputs).invoke(run.snapshot, case, asyncio.Event())

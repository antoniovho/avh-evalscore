"""Schedule immutable external evidence without accessing target providers."""

from copy import deepcopy
from dataclasses import replace

from evalscore.application.commands.traces import ScheduleTraceRunCommand
from evalscore.application.ports.input.traces.schedule_trace_run_port import ScheduleTraceRunPort
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.persistence.traces.imported_trace_repository_port import (
    ImportedTraceRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.traces.imported_trace import TraceRunInput


class ScheduleTraceRunUseCase(ScheduleTraceRunPort):
    def __init__(
        self,
        evaluations: EvaluationRepositoryPort,
        runs: EvaluationRunRepositoryPort,
        traces: ImportedTraceRepositoryPort,
        clock: ClockPort,
        identifiers: IdentifierGeneratorPort,
    ) -> None:
        self._evaluations, self._runs, self._traces = evaluations, runs, traces
        self._clock, self._identifiers = clock, identifiers

    async def execute(self, command: ScheduleTraceRunCommand) -> EvaluationRun:
        if not 1 <= len(command.bindings) <= 100:
            raise ValidationError("trace runs require between 1 and 100 case bindings")
        ids = [binding.case_id for binding in command.bindings]
        if len(set(ids)) != len(ids):
            raise ValidationError("trace run case bindings must be unique")
        evaluation = await self._evaluations.find_by_id(command.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(command.evaluation_id))
        cases = {
            case.identifier: case
            for case in await self._evaluations.list_cases(evaluation.identifier)
        }
        inputs = []
        selected = []
        for binding in command.bindings:
            if binding.case_id not in cases:
                raise EntityNotFoundError("evaluation case", str(binding.case_id))
            trace = await self._traces.find_by_id(binding.trace_id)
            if trace is None:
                raise EntityNotFoundError("imported trace", str(binding.trace_id))
            inputs.append(
                TraceRunInput(
                    binding.case_id,
                    trace.identifier,
                    trace.output,
                    trace.trace,
                )
            )
            selected.append(deepcopy(cases[binding.case_id]))
        return await self._runs.save(
            EvaluationRun(
                identifier=self._identifiers.new(),
                evaluation_id=evaluation.identifier,
                snapshot=replace(evaluation, repetitions=1),
                status=EvaluationRunStatus.CREATED,
                created_at=self._clock.now(),
                case_snapshot=tuple(selected),
                trace_inputs=tuple(inputs),
            )
        )

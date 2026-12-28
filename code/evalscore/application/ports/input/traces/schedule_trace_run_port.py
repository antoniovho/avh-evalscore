from typing import Protocol

from evalscore.application.commands.traces import ScheduleTraceRunCommand
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun


class ScheduleTraceRunPort(Protocol):
    async def execute(self, command: ScheduleTraceRunCommand) -> EvaluationRun: ...

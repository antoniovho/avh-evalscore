"""Schedule optimization against pinned evidence, never mutable live evaluation data."""

from copy import deepcopy

from evalscore.application.commands.optimizations import CreatePromptOptimizationCommand
from evalscore.application.ports.input.optimizations.create_prompt_optimization_port import (
    CreatePromptOptimizationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationStatus,
    PromptOptimization,
)
from evalscore.domain.model.prompts.prompt_reference import PromptSource


class CreatePromptOptimizationUseCase(CreatePromptOptimizationPort):
    def __init__(
        self,
        runs: EvaluationRunRepositoryPort,
        jobs: PromptOptimizationRepositoryPort,
        clock: ClockPort,
        identifiers: IdentifierGeneratorPort,
    ) -> None:
        self._runs, self._jobs, self._clock, self._identifiers = runs, jobs, clock, identifiers

    async def execute(self, command: CreatePromptOptimizationCommand) -> PromptOptimization:
        run = await self._runs.find_by_id(command.source_run_id)
        if run is None:
            raise EntityNotFoundError("evaluation run", str(command.source_run_id))
        if run.status is not EvaluationRunStatus.COMPLETED:
            raise ValidationError("optimization requires a completed source run")
        if run.prompt_snapshot is None or run.prompt_snapshot.source is not PromptSource.LOCAL:
            raise ValidationError("optimization requires a LOCAL prompt snapshot")
        if run.snapshot.scorecard.judge is None:
            raise ValidationError("optimization requires a scorecard judge for GEPA reflection")
        known = tuple(metric.identifier for metric in run.snapshot.scorecard.metrics)
        metric_ids = command.metric_ids if command.metric_ids is not None else known
        if (
            not metric_ids
            or len(set(metric_ids)) != len(metric_ids)
            or set(metric_ids) - set(known)
        ):
            raise ValidationError("optimization metric IDs must be unique members of the scorecard")
        failed = {
            result.case_id
            for result in await self._runs.list_results(run.identifier)
            if any(
                metric.metric_id in metric_ids
                and metric.passed is False
                and metric.error_code is None
                for metric in result.metric_scores
            )
        }
        training_ids = tuple(
            case.identifier for case in run.case_snapshot if case.identifier in failed
        )
        if len(training_ids) < 2:
            raise ValidationError(
                "GEPA requires at least two distinct cases with failed selected metrics"
            )
        now = self._clock.now()
        job = PromptOptimization(
            self._identifiers.new(),
            deepcopy(run),
            tuple(metric_ids),
            training_ids,
            command.settings,
            OptimizationStatus.PENDING,
            now,
            now,
        )
        job.validate_candidate(job.base_messages)
        return await self._jobs.create(job)

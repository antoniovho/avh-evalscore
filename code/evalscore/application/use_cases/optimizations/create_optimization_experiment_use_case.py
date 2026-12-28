"""Evaluate candidates against the original baseline and full immutable dataset."""

from copy import deepcopy
from dataclasses import replace

from evalscore.application.commands.optimizations import CreateOptimizationExperimentCommand
from evalscore.application.ports.input.optimizations.create_optimization_experiment_port import (
    CreateOptimizationExperimentPort,
)
from evalscore.application.ports.output.persistence.experiments.experiment_repository_port import (
    ExperimentRepositoryPort,
)
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.application.services.prompt_resolution import PromptResolver
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.experiments.experiment import Experiment, ExperimentVariant
from evalscore.domain.model.optimizations.prompt_optimization import OptimizationStatus
from evalscore.domain.model.prompts.prompt_reference import PromptRef, PromptSource


class CreateOptimizationExperimentUseCase(CreateOptimizationExperimentPort):
    def __init__(
        self,
        jobs: PromptOptimizationRepositoryPort,
        experiments: ExperimentRepositoryPort,
        prompts: PromptResolver,
        availability: EvaluationAvailabilityPort,
        clock: ClockPort,
        identifiers: IdentifierGeneratorPort,
    ) -> None:
        self._jobs, self._experiments, self._prompts = jobs, experiments, prompts
        self._availability, self._clock, self._identifiers = availability, clock, identifiers

    async def execute(self, command: CreateOptimizationExperimentCommand) -> Experiment:
        job = await self._jobs.find_by_id(command.optimization_id)
        if job is None:
            raise EntityNotFoundError("prompt optimization", str(command.optimization_id))
        if job.status is not OptimizationStatus.COMPLETED or not job.candidate_versions:
            raise ValidationError("optimization must be completed with candidates")
        if (
            not command.name.strip()
            or len(command.name) > 255
            or not 1 <= command.repetitions <= 10
        ):
            raise ValidationError("invalid optimization experiment name or repetitions")
        source = job.source_run
        now = self._clock.now()
        runs, variants = [], []
        for version in (None, *job.candidate_versions):
            name = "baseline" if version is None else f"candidate-{version}"
            evaluation = replace(deepcopy(source.snapshot), repetitions=command.repetitions)
            prompt = source.prompt_snapshot
            if version is not None:
                evaluation.target = replace(
                    evaluation.target,
                    prompt=PromptRef(PromptSource.LOCAL, str(job.identifier), version),
                )
                pinned = await self._prompts.pin(evaluation, source.case_snapshot)
                evaluation, prompt = pinned.evaluation, pinned.prompt_snapshot
            (await self._availability.check(evaluation)).require_available()
            run = EvaluationRun(
                identifier=self._identifiers.new(),
                evaluation_id=source.evaluation_id,
                snapshot=evaluation,
                status=EvaluationRunStatus.CREATED,
                created_at=now,
                case_snapshot=deepcopy(source.case_snapshot),
                prompt_snapshot=prompt,
            )
            runs.append(run)
            variants.append(ExperimentVariant(name, evaluation.target, run.identifier, run.status))
        experiment = Experiment(
            identifier=self._identifiers.new(),
            name=command.name,
            description=f"Candidates from optimization {job.identifier}",
            evaluation_id=source.evaluation_id,
            variants=tuple(variants),
            baseline_variant="baseline",
            repetitions=command.repetitions,
            created_at=now,
            updated_at=now,
        )
        return await self._experiments.create(experiment, runs)

from copy import deepcopy
from dataclasses import replace

from evalscore.application.commands.experiments import CreateExperimentCommand
from evalscore.application.ports.input.experiments.create_experiment_port import (
    CreateExperimentPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.persistence.experiments import (
    experiment_repository_port,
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
from evalscore.domain.model.experiments.experiment import (
    MAX_EXPERIMENT_REPETITIONS,
    ArenaStatus,
    Experiment,
    ExperimentVariant,
)


class CreateExperimentUseCase(CreateExperimentPort):
    """Schedule one run per variant over the same cases and persist the experiment."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        experiment_repository: experiment_repository_port.ExperimentRepositoryPort,
        availability: EvaluationAvailabilityPort,
        prompt_resolver: PromptResolver,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._experiment_repository = experiment_repository
        self._availability = availability
        self._prompt_resolver = prompt_resolver
        self._clock = clock
        self._identifier_generator = identifier_generator

    async def execute(self, command: CreateExperimentCommand) -> Experiment:
        """Create the experiment; variants differ from the evaluation only in their target."""
        evaluation = await self._evaluation_repository.find_by_id(command.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(command.evaluation_id))
        if command.arena_criteria is not None and evaluation.scorecard.judge is None:
            raise ValidationError("an arena requires the evaluation scorecard to configure a judge")
        repetitions = command.repetitions or min(evaluation.repetitions, MAX_EXPERIMENT_REPETITIONS)
        cases = await self._evaluation_repository.list_cases(evaluation.identifier)
        created_at = self._clock.now()
        runs: list[EvaluationRun] = []
        variants: list[ExperimentVariant] = []
        for variant in command.variants:
            configured = replace(evaluation, target=variant.target, repetitions=repetitions)
            (await self._availability.check(configured)).require_available()
            pinned = await self._prompt_resolver.pin(configured, cases)
            run = EvaluationRun(
                identifier=self._identifier_generator.new(),
                evaluation_id=evaluation.identifier,
                snapshot=pinned.evaluation,
                status=EvaluationRunStatus.CREATED,
                created_at=created_at,
                case_snapshot=tuple(deepcopy(case) for case in cases),
                prompt_snapshot=pinned.prompt_snapshot,
            )
            runs.append(run)
            variants.append(
                ExperimentVariant(
                    name=variant.name,
                    target=variant.target,
                    run_id=run.identifier,
                    run_status=run.status,
                )
            )
        experiment = Experiment(
            identifier=self._identifier_generator.new(),
            name=command.name,
            description=command.description,
            evaluation_id=evaluation.identifier,
            variants=tuple(variants),
            baseline_variant=command.baseline_variant,
            repetitions=repetitions,
            created_at=created_at,
            updated_at=created_at,
            arena_criteria=command.arena_criteria,
            arena_status=(
                ArenaStatus.NOT_REQUESTED if command.arena_criteria is None else ArenaStatus.PENDING
            ),
        )
        return await self._experiment_repository.create(experiment, runs)

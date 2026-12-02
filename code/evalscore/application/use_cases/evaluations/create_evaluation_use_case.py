from evalscore.application.commands.evaluations import CreateEvaluationCommand
from evalscore.application.ports.input.evaluations.create_evaluation_port import (
    CreateEvaluationPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluations.evaluation import Evaluation


class CreateEvaluationUseCase(CreateEvaluationPort):
    """Create and persist a new evaluation aggregate."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
        availability: EvaluationAvailabilityPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._clock = clock
        self._identifier_generator = identifier_generator
        self._availability = availability

    async def execute(self, command: CreateEvaluationCommand) -> Evaluation:
        """Create an evaluation with the configured target and evaluator."""
        created_at = self._clock.now()
        evaluation = Evaluation(
            identifier=self._identifier_generator.new(),
            name=command.name,
            description=command.description,
            target=command.target,
            evaluator=command.evaluator,
            repetitions=command.repetitions,
            concurrency=command.concurrency,
            created_at=created_at,
            updated_at=created_at,
        )
        (await self._availability.check(evaluation)).require_available()
        return await self._evaluation_repository.save(evaluation)

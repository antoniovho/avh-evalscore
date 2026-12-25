from evalscore.application.commands.evaluations import CreateEvaluationCaseCommand
from evalscore.application.ports.input.evaluations.create_evaluation_case_port import (
    CreateEvaluationCasePort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class CreateEvaluationCaseUseCase(CreateEvaluationCasePort):
    """Validate the parent evaluation and persist a new owned case."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._clock = clock
        self._identifier_generator = identifier_generator

    async def execute(self, command: CreateEvaluationCaseCommand) -> EvaluationCase:
        """Create a case only when its evaluation exists."""
        evaluation = await self._evaluation_repository.find_by_id(command.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(command.evaluation_id))
        created_at = self._clock.now()
        return await self._evaluation_repository.save_case(
            EvaluationCase(
                identifier=self._identifier_generator.new(),
                evaluation_id=evaluation.identifier,
                kind=command.kind,
                input=command.input,
                messages=command.messages,
                expected_output=command.expected_output,
                created_at=created_at,
                updated_at=created_at,
                expected_steps=command.expected_steps,
                forbidden_steps=command.forbidden_steps,
                strict_order=command.strict_order,
                details=command.details,
            )
        )

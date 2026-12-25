from datetime import timedelta

from evalscore.application.commands.evaluations import ImportEvaluationCasesCommand
from evalscore.application.ports.input.evaluations.import_evaluation_cases_port import (
    ImportEvaluationCasesPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.ports.output.system.identifier_generator_port import (
    IdentifierGeneratorPort,
)
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.exceptions.case_import_errors import (
    CaseImportRecordError,
    InvalidCaseImportError,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError


class ImportEvaluationCasesUseCase(ImportEvaluationCasesPort):
    """Validate every imported record before persisting any of them."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        clock: ClockPort,
        identifier_generator: IdentifierGeneratorPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._clock = clock
        self._identifier_generator = identifier_generator

    async def execute(self, command: ImportEvaluationCasesCommand) -> list[EvaluationCase]:
        """Append all records to an existing evaluation, or reject the whole import."""
        evaluation = await self._evaluation_repository.find_by_id(command.evaluation_id)
        if evaluation is None:
            raise EntityNotFoundError("evaluation", str(command.evaluation_id))
        imported_at = self._clock.now()
        cases: list[EvaluationCase] = []
        invalid_records: list[CaseImportRecordError] = []
        for position, record in enumerate(command.records):
            content = record.content
            # Cases are listed by creation time; offsetting each record keeps document order.
            created_at = imported_at + timedelta(microseconds=position)
            try:
                cases.append(
                    EvaluationCase(
                        identifier=self._identifier_generator.new(),
                        evaluation_id=evaluation.identifier,
                        kind=content.kind,
                        input=content.input,
                        messages=content.messages,
                        expected_output=content.expected_output,
                        created_at=created_at,
                        updated_at=created_at,
                        expected_steps=content.expected_steps,
                        forbidden_steps=content.forbidden_steps,
                        strict_order=content.strict_order,
                        details=content.details,
                    )
                )
            except ValidationError as error:
                invalid_records.append(
                    CaseImportRecordError(record.line_number, error.error_description)
                )
        if invalid_records:
            raise InvalidCaseImportError(tuple(invalid_records))
        if not cases:
            return []
        return await self._evaluation_repository.save_cases(cases)

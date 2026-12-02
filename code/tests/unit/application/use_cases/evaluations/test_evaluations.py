import pytest

from evalscore.application.commands.evaluations import (
    UpdateEvaluationCaseCommand,
    UpdateEvaluationCommand,
)
from evalscore.application.use_cases.evaluations.create_evaluation_case_use_case import (
    CreateEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.create_evaluation_use_case import (
    CreateEvaluationUseCase,
)
from evalscore.application.use_cases.evaluations.get_evaluation_case_use_case import (
    GetEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.get_evaluation_use_case import GetEvaluationUseCase
from evalscore.application.use_cases.evaluations.update_evaluation_case_use_case import (
    UpdateEvaluationCaseUseCase,
)
from evalscore.application.use_cases.evaluations.update_evaluation_use_case import (
    UpdateEvaluationUseCase,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCaseKind,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_configuration_unavailable_error import (
    EvaluationConfigurationUnavailableError,
)
from tests.mothers.application import (
    CASE_ID,
    EVALUATION_ID,
    FIXED_TIME,
    AvailableEvaluationChecker,
    FixedClock,
    InMemoryEvaluationRepository,
    SequenceIdentifiers,
    UnavailableEvaluationChecker,
    _a_create_evaluation_case_command,
    _a_create_evaluation_command,
    _an_evaluation,
    _an_evaluation_case,
)


class TestCreateEvaluationUseCase:
    async def test_when_command_is_valid_expect_evaluation_persisted(self) -> None:
        repository = InMemoryEvaluationRepository()
        use_case = CreateEvaluationUseCase(
            repository,
            FixedClock(),
            SequenceIdentifiers([EVALUATION_ID]),
            AvailableEvaluationChecker(),
        )

        evaluation = await use_case.execute(_a_create_evaluation_command())

        assert evaluation.identifier == EVALUATION_ID
        assert repository.evaluations[EVALUATION_ID] == evaluation
        assert evaluation.created_at == FIXED_TIME

    async def test_when_judge_is_unavailable_expect_evaluation_is_not_persisted(self) -> None:
        repository = InMemoryEvaluationRepository()
        use_case = CreateEvaluationUseCase(
            repository,
            FixedClock(),
            SequenceIdentifiers([EVALUATION_ID]),
            UnavailableEvaluationChecker(),
        )

        with pytest.raises(EvaluationConfigurationUnavailableError, match="judge model"):
            await use_case.execute(_a_create_evaluation_command())

        assert repository.evaluations == {}


class TestCreateEvaluationCaseUseCase:
    async def test_when_parent_evaluation_is_missing_expect_not_found_error(self) -> None:
        repository = InMemoryEvaluationRepository()
        use_case = CreateEvaluationCaseUseCase(
            repository, FixedClock(), SequenceIdentifiers([CASE_ID])
        )

        with pytest.raises(EntityNotFoundError) as raised:
            await use_case.execute(_a_create_evaluation_case_command())

        assert str(raised.value) == f"evaluation '{EVALUATION_ID}' was not found"


class TestEvaluationAuthoringQueriesAndUpdates:
    async def test_when_evaluation_exists_expect_get_and_update(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        repository = InMemoryEvaluationRepository()
        await repository.save(evaluation)

        retrieved = await GetEvaluationUseCase(repository).execute(EVALUATION_ID)
        updated = await UpdateEvaluationUseCase(
            repository, FixedClock(), AvailableEvaluationChecker()
        ).execute(
            EVALUATION_ID,
            UpdateEvaluationCommand(
                name="Updated quality suite",
                description=None,
                target=evaluation.target,
                evaluator=evaluation.evaluator,
                repetitions=2,
                concurrency=1,
            ),
        )

        assert retrieved is evaluation
        assert updated.name == "Updated quality suite"
        assert updated.repetitions == 2

    async def test_when_updated_judge_is_unavailable_expect_existing_suite_is_unchanged(
        self,
    ) -> None:
        evaluation = _an_evaluation(repetitions=1)
        repository = InMemoryEvaluationRepository()
        await repository.save(evaluation)
        use_case = UpdateEvaluationUseCase(repository, FixedClock(), UnavailableEvaluationChecker())

        with pytest.raises(EvaluationConfigurationUnavailableError, match="judge model"):
            await use_case.execute(
                EVALUATION_ID,
                UpdateEvaluationCommand(
                    name="Unavailable judge",
                    description=evaluation.description,
                    target=evaluation.target,
                    evaluator=evaluation.evaluator,
                    repetitions=evaluation.repetitions,
                    concurrency=evaluation.concurrency,
                ),
            )

        assert repository.evaluations[EVALUATION_ID] is evaluation
        assert evaluation.name == "Customer support response quality"

    async def test_when_case_exists_expect_get_and_update(self) -> None:
        evaluation = _an_evaluation(repetitions=1)
        evaluation_case = _an_evaluation_case()
        repository = InMemoryEvaluationRepository()
        await repository.save(evaluation)
        await repository.save_case(evaluation_case)

        retrieved = await GetEvaluationCaseUseCase(repository).execute(EVALUATION_ID, CASE_ID)
        updated = await UpdateEvaluationCaseUseCase(repository, FixedClock()).execute(
            EVALUATION_ID,
            CASE_ID,
            UpdateEvaluationCaseCommand(
                kind=EvaluationCaseKind.SINGLE_TURN,
                input="How can I update my payment method?",
                messages=(),
                expected_output="Explain the payment-method update process.",
            ),
        )

        assert retrieved is evaluation_case
        assert updated.input == "How can I update my payment method?"

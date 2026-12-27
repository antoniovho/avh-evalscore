from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from evalscore.application.queries.prompts import ListPromptsQuery, ListPromptVersionsQuery
from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.evaluations.evaluation import (
    Evaluation,
    TargetConfiguration,
    TargetKind,
)
from evalscore.domain.model.evaluations.evaluation_case import (
    EvaluationCase,
    EvaluationCaseKind,
    TrajectoryStepExpectation,
)
from evalscore.domain.model.exceptions.prompt_name_conflict_error import PromptNameConflictError
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_template import PromptMessage, PromptRole
from evalscore.domain.model.traces.evaluation_trace import EvaluationTrace, TraceStep, TraceStepKind
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.evaluation_run_persistence_adapter import (  # noqa: E501
    EvaluationRunPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.repositories.evaluation_run_repository import (  # noqa: E501
    EvaluationRunRepository,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.evaluation_persistence_adapter import (  # noqa: E501
    EvaluationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.evaluations.persistence.repositories.evaluation_repository import (  # noqa: E501
    EvaluationRepository,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.prompt_persistence_adapter import (  # noqa: E501
    PromptPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.repositories.prompt_repository import (  # noqa: E501
    PromptRepository,
)
from tests.mothers.evaluations import (
    RUN_ID,
    a_case_details,
    a_metric_result,
    a_result,
    a_run,
    a_scorecard,
    a_trajectory_case,
    an_evaluation,
)
from tests.mothers.prompts import SUPPORT_MESSAGES

NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


@pytest.mark.integration
async def test_postgres_repositories_round_trip_authoring_run_and_trace(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    database = integration_database
    sessions = PostgresSessionProvider(database)
    evaluation_repository = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    run_repository = EvaluationRunPersistenceAdapter(
        EvaluationRunRepository(sessions), TraceSettings()
    )
    evaluation = _evaluation()
    evaluation_case = _trajectory_case(evaluation)
    evaluation_run = EvaluationRun(
        identifier=uuid4(),
        evaluation_id=evaluation.identifier,
        snapshot=evaluation,
        status=EvaluationRunStatus.CREATED,
        created_at=NOW,
        case_snapshot=(evaluation_case,),
    )

    await evaluation_repository.save(evaluation)
    await evaluation_repository.save_case(evaluation_case)
    await run_repository.save(evaluation_run)
    claimed = await run_repository.claim_next_created(NOW)

    assert claimed is not None
    assert claimed.status is EvaluationRunStatus.RUNNING
    assert claimed.case_snapshot[0].expected_steps == evaluation_case.expected_steps

    result = EvaluationResult(
        identifier=uuid4(),
        run_id=evaluation_run.identifier,
        case_id=evaluation_case.identifier,
        attempt=1,
        output="Order ORD-123 is dispatched.",
        score=1.0,
        passed=True,
        reasoning="The target used the expected tool.",
        created_at=NOW,
        trace=EvaluationTrace(
            steps=(
                TraceStep(
                    kind=TraceStepKind.TOOL,
                    name="get_order",
                    input='{"orderId": "ORD-123"}',
                    output='{"status": "dispatched"}',
                    started_at=NOW,
                    finished_at=NOW,
                ),
            )
        ),
        metric_scores=(
            replace(
                a_metric_result(),
                judge_trace=EvaluationTrace(
                    steps=(
                        TraceStep(
                            kind=TraceStepKind.MODEL,
                            name="openai/gpt-4.1-mini",
                            input='{"prompt": "Judge the answer"}',
                            output='{"score": 1}',
                            started_at=NOW,
                            finished_at=NOW,
                            metadata={"role": "judge"},
                        ),
                    )
                ),
            ),
        ),
    )
    await run_repository.save_result(result)

    persisted_cases = await evaluation_repository.list_cases(evaluation.identifier)
    persisted_results = await run_repository.list_results(evaluation_run.identifier)

    assert persisted_cases == [evaluation_case]
    assert persisted_results[0].trace == result.trace
    assert persisted_results[0].metric_scores == result.metric_scores


@pytest.mark.integration
async def test_postgres_results_keep_full_content_up_to_the_storage_limit(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    sessions = PostgresSessionProvider(integration_database)
    evaluations = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    full = EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings())
    capped = EvaluationRunPersistenceAdapter(
        EvaluationRunRepository(sessions), TraceSettings(max_field_chars=10_000)
    )
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await full.save(a_run())
    long_result = replace(a_result(), output="o" * 60_000)
    capped_result = replace(long_result, identifier=UUID(int=100), attempt=2)
    await full.save_result(long_result)
    await capped.save_result(capped_result)

    stored = await full.find_result(RUN_ID, long_result.identifier)
    stored_capped = await full.find_result(RUN_ID, capped_result.identifier)
    other_run = await full.find_result(UUID(int=99), long_result.identifier)

    assert stored == long_result
    assert stored_capped is not None
    assert len(stored_capped.output or "") == 10_000
    assert stored_capped.output_truncated is True
    assert other_run is None


def _evaluation() -> Evaluation:
    return Evaluation(
        identifier=uuid4(),
        name="Runtime trajectory",
        description=None,
        target=TargetConfiguration(
            kind=TargetKind.HTTP,
            profile="runtime",
        ),
        scorecard=a_scorecard(),
        repetitions=1,
        concurrency=1,
        created_at=NOW,
        updated_at=NOW,
    )


def _trajectory_case(evaluation: Evaluation) -> EvaluationCase:
    return EvaluationCase(
        identifier=uuid4(),
        evaluation_id=evaluation.identifier,
        kind=EvaluationCaseKind.TRAJECTORY,
        input="Where is my order?",
        messages=(),
        expected_output="Order status.",
        expected_steps=(TrajectoryStepExpectation(TraceStepKind.TOOL, "get_order"),),
        forbidden_steps=(TrajectoryStepExpectation(TraceStepKind.AGENT, "billing"),),
        strict_order=True,
        created_at=NOW,
        updated_at=NOW,
    )


@pytest.mark.integration
async def test_postgres_save_cases_persists_details_in_creation_order(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    repository = EvaluationPersistenceAdapter(
        EvaluationRepository(PostgresSessionProvider(integration_database))
    )
    evaluation = _evaluation()
    await repository.save(evaluation)
    cases = [
        replace(
            _trajectory_case(evaluation),
            identifier=UUID(int=100 - index),
            created_at=NOW + timedelta(microseconds=index),
            updated_at=NOW,
            details=a_case_details(),
        )
        for index in range(3)
    ]

    await repository.save_cases(cases)

    assert await repository.list_cases(evaluation.identifier) == cases


@pytest.mark.integration
async def test_postgres_prompts_keep_versions_and_reject_duplicate_names(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    repository = PromptPersistenceAdapter(
        PromptRepository(PostgresSessionProvider(integration_database))
    )
    name = f"support-agent-{uuid4()}"
    prompt = Prompt(
        identifier=uuid4(),
        name=name,
        description="Support",
        latest_version=0,
        created_at=NOW,
        updated_at=NOW,
    )
    first = prompt.add_version(SUPPORT_MESSAGES, PromptVersionOrigin.MANUAL, NOW, author="ana")
    await repository.save(prompt, first)
    second = prompt.add_version(
        (PromptMessage(role=PromptRole.SYSTEM, content="Be brief with {{customerName}}."),),
        PromptVersionOrigin.MANUAL,
        NOW + timedelta(seconds=1),
        notes="Shorter",
    )
    await repository.save(prompt, second)
    duplicate = replace(prompt, identifier=uuid4(), latest_version=0)
    duplicate_version = duplicate.add_version(SUPPORT_MESSAGES, PromptVersionOrigin.MANUAL, NOW)

    with pytest.raises(PromptNameConflictError):
        await repository.save(duplicate, duplicate_version)

    assert await repository.find_by_id(prompt.identifier) == prompt
    assert await repository.find_version(prompt.identifier, 1) == first
    page = await repository.find_page(ListPromptsQuery(offset=0, limit=10, name=name.upper()))
    assert (page.data, page.total) == ((prompt,), 1)
    versions = await repository.find_versions_page(
        ListPromptVersionsQuery(prompt_id=prompt.identifier, offset=0, limit=10)
    )
    assert (versions.data, versions.total) == ((second, first), 2)

import asyncio
from dataclasses import replace

import pytest
from sqlalchemy.exc import IntegrityError

from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationResultRecord,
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
from tests.mothers.evaluations import NOW, a_result, a_run, a_trajectory_case, an_evaluation

pytestmark = pytest.mark.integration


async def test_concurrent_claims_only_return_pending_run_once(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    database = integration_database
    sessions = PostgresSessionProvider(database)
    evaluations = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    runs = EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings())
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())

    claims = await asyncio.gather(runs.claim_next_created(NOW), runs.claim_next_created(NOW))

    claimed = [run for run in claims if run is not None]
    assert len(claimed) == 1
    assert claimed[0].identifier == a_run().identifier
    assert claimed[0].status is EvaluationRunStatus.RUNNING


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("attempt", 0, "ck_evaluation_results_attempt"),
        ("score", -0.1, "ck_evaluation_results_score"),
        ("score", 1.1, "ck_evaluation_results_score"),
        ("status", "UNKNOWN", "ck_evaluation_results_status"),
        ("status", "FAILED", "ck_evaluation_results_status_consistency"),
        ("score", None, "ck_evaluation_results_status_consistency"),
        ("passed", None, "ck_evaluation_results_status_consistency"),
        ("error_message", "boom", "ck_evaluation_results_status_consistency"),
    ],
    ids=[
        "non-positive-attempt",
        "negative-score",
        "score-above-one",
        "unknown-status",
        "status-contradicts-verdict",
        "verdict-without-score",
        "status-without-verdict",
        "verdict-with-error",
    ],
)
async def test_result_constraints_reject_invalid_persisted_values(
    integration_database: PostgresDatabaseConfiguration,
    field: str,
    value: int | float | str | None,
    constraint: str,
) -> None:
    database = integration_database
    sessions = PostgresSessionProvider(database)
    evaluations = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    runs = EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings())
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())
    await runs.save_result(a_result())

    async with database.session_factory() as session:
        record = await session.get(EvaluationResultRecord, a_result().identifier)
        setattr(record, field, value)
        with pytest.raises(IntegrityError, match=constraint):
            await session.commit()

    assert await runs.list_results(a_run().identifier) == [a_result()]


async def test_result_attempt_cannot_be_duplicated_with_different_identifier(
    integration_database: PostgresDatabaseConfiguration,
) -> None:
    database = integration_database
    sessions = PostgresSessionProvider(database)
    evaluations = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    runs = EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings())
    await evaluations.save(an_evaluation())
    await evaluations.save_case(a_trajectory_case())
    await runs.save(a_run())
    await runs.save_result(a_result())
    duplicate = replace(a_result(), identifier=an_evaluation().identifier)

    with pytest.raises(IntegrityError, match="uq_evaluation_results_run_case_attempt"):
        await runs.save_result(duplicate)

    assert await runs.list_results(a_run().identifier) == [a_result()]

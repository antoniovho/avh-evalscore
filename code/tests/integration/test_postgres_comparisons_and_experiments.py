import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from evalscore.application.queries.experiments import ListExperimentsQuery
from evalscore.config import TraceSettings
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.experiments.arena_execution import ARENA_LEASE
from evalscore.domain.model.experiments.experiment import ArenaMatch, ArenaStatus
from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.comparison_settings_persistence_adapter import (  # noqa: E501
    EvaluationBaselinePersistenceAdapter,
    GatePolicyPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.repositories.comparison_settings_repository import (  # noqa: E501
    EvaluationBaselineRepository,
    GatePolicyRepository,
)
from evalscore.infrastructure.adapters.output.evaluation_runs.persistence.dtos.evaluation_run_dto import (  # noqa: E501
    EvaluationRunRecord,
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
from evalscore.infrastructure.adapters.output.experiments.persistence.experiment_persistence_adapter import (  # noqa: E501
    ExperimentPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.repositories.experiment_repository import (  # noqa: E501
    ExperimentRepository,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.annotation_persistence_adapter import (  # noqa: E501
    AnnotationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.dtos.annotation_dto import (  # noqa: E501
    AnnotationRecord,
)
from evalscore.infrastructure.adapters.output.reliability.persistence.repositories.annotation_repository import (  # noqa: E501
    AnnotationRepository,
)
from tests.mothers.comparisons import a_baseline, a_gate_policy
from tests.mothers.evaluations import (
    CASE_ID,
    EVALUATION_ID,
    NOW,
    a_run,
    a_trajectory_case,
    an_evaluation,
)
from tests.mothers.experiments import RUN_IDS, a_scored_result, an_experiment

pytestmark = pytest.mark.integration


@pytest.fixture
async def repositories(integration_database):
    sessions = PostgresSessionProvider(integration_database)
    await EvaluationPersistenceAdapter(EvaluationRepository(sessions)).save(an_evaluation())
    return (
        sessions,
        EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings()),
        ExperimentPersistenceAdapter(ExperimentRepository(sessions)),
    )


async def test_when_settings_are_upserted_expect_replacement_and_delete(repositories):
    sessions, runs, _ = repositories
    for identifier in (RUN_IDS["base"], RUN_IDS["fast"]):
        await runs.save(replace(a_run(), identifier=identifier))
    baselines = EvaluationBaselinePersistenceAdapter(EvaluationBaselineRepository(sessions))
    policies = GatePolicyPersistenceAdapter(GatePolicyRepository(sessions))
    assert await baselines.find(EVALUATION_ID) is None
    assert await policies.find(EVALUATION_ID) is None
    for baseline in (a_baseline(), replace(a_baseline(), run_id=RUN_IDS["fast"])):
        assert await baselines.save(baseline) == baseline
        assert await baselines.find(EVALUATION_ID) == baseline
    for policy in (
        a_gate_policy(required_metrics=("accuracy",)),
        a_gate_policy(min_pass_rate=None, max_cost_increase=0.2),
    ):
        assert await policies.save(policy) == policy
        assert await policies.find(EVALUATION_ID) == policy
    for repository in (baselines, policies):
        assert await repository.delete(EVALUATION_ID) is True
        assert await repository.find(EVALUATION_ID) is None
        assert await repository.delete(EVALUATION_ID) is False


async def test_when_baseline_run_is_missing_expect_foreign_key_failure(repositories):
    sessions, _, _ = repositories
    repository = EvaluationBaselinePersistenceAdapter(EvaluationBaselineRepository(sessions))
    with pytest.raises(IntegrityError):
        await repository.save(a_baseline())
    assert await repository.find(EVALUATION_ID) is None


async def test_when_settings_are_written_concurrently_expect_one_complete_row(repositories):
    sessions, _, _ = repositories
    repository = GatePolicyPersistenceAdapter(GatePolicyRepository(sessions))
    policies = [a_gate_policy(min_pass_rate=rate) for rate in (0.5, 0.8, 1)]
    await asyncio.gather(*(repository.save(policy) for policy in policies))
    assert await repository.find(EVALUATION_ID) in policies


async def test_when_experiment_runs_finish_expect_live_status_and_single_arena_claim(repositories):
    _, runs, experiments = repositories
    experiment = an_experiment(arena_criteria="Be accurate", arena_status=ArenaStatus.PENDING)
    variant_runs = [
        replace(
            a_run(),
            identifier=variant.run_id,
            snapshot=replace(an_evaluation(), target=variant.target),
        )
        for variant in experiment.variants
    ]
    created = await experiments.create(experiment, variant_runs)
    assert [variant.run_status for variant in created.variants] == [EvaluationRunStatus.CREATED] * 2
    assert await experiments.claim_next_pending_arena(NOW) is None
    for run in variant_runs:
        run.start(NOW)
        run.complete(NOW)
        await runs.save(run)
    assert await experiments.find_by_id(experiment.identifier) == experiment
    page = await experiments.find_page(
        ListExperimentsQuery(offset=0, evaluation_id=EVALUATION_ID, limit=1)
    )
    assert page.data == (experiment,)
    assert page.total == 1
    assert (
        await experiments.find_page(ListExperimentsQuery(offset=0, limit=20, evaluation_id=uuid4()))
    ).total == 0
    assert (await experiments.find_page(ListExperimentsQuery(offset=1, limit=20))).data == ()
    claimed = [
        item
        for item in await asyncio.gather(
            experiments.claim_next_pending_arena(NOW), experiments.claim_next_pending_arena(NOW)
        )
        if item is not None
    ]
    assert len(claimed) == 1
    assert claimed[0].arena_status is ArenaStatus.RUNNING
    claimed[0].complete_arena((ArenaMatch(CASE_ID, ("base", "fast"), "fast"),), NOW)
    saved = await experiments.save(claimed[0])
    assert await experiments.find_by_id(experiment.identifier) == saved
    assert saved.arena_matches[0].winner == "fast"
    assert saved.arena_status is ArenaStatus.COMPLETED
    assert await experiments.claim_next_pending_arena(NOW) is None


async def test_when_arena_claim_expires_expect_recovery_and_fenced_old_worker(repositories):
    _, _, experiments = repositories
    experiment = an_experiment(arena_criteria="Be accurate", arena_status=ArenaStatus.PENDING)
    variant_runs = [
        replace(a_run(), identifier=variant.run_id, status=EvaluationRunStatus.COMPLETED)
        for variant in experiment.variants
    ]
    await experiments.create(experiment, variant_runs)
    abandoned = await experiments.claim_next_pending_arena(NOW)
    assert abandoned is not None
    assert (
        await experiments.claim_next_pending_arena(NOW + ARENA_LEASE - timedelta(seconds=1)) is None
    )
    recovered_at = NOW + ARENA_LEASE
    claims = await asyncio.gather(
        experiments.claim_next_pending_arena(recovered_at),
        experiments.claim_next_pending_arena(recovered_at),
    )
    (recovered,) = [claim for claim in claims if claim is not None]
    abandoned.complete_arena((), recovered_at)
    saved = await experiments.save(abandoned, claimed_at=NOW)
    assert saved.arena_status is ArenaStatus.RUNNING
    assert saved.updated_at == recovered_at
    recovered.fail_arena("deadline", recovered_at + timedelta(seconds=1))
    saved = await experiments.save(recovered, claimed_at=recovered_at)
    assert saved.arena_status is ArenaStatus.FAILED
    assert (await experiments.save(abandoned, claimed_at=NOW)).arena_status is ArenaStatus.FAILED


async def test_when_variant_insert_fails_expect_experiment_and_runs_rolled_back(repositories):
    sessions, _, experiments = repositories
    experiment = an_experiment()
    # Omit the second run: its variant violates the run foreign key, after the first
    # run and experiment have already been flushed inside the transaction.
    with pytest.raises(IntegrityError):
        await experiments.create(experiment, [replace(a_run(), identifier=RUN_IDS["base"])])
    assert await experiments.find_by_id(experiment.identifier) is None
    async with sessions.session() as session:
        assert list((await session.scalars(select(EvaluationRunRecord))).all()) == []


async def test_annotation_upserts_are_atomic_and_constraints_rollback(repositories):
    sessions, runs, _ = repositories
    await EvaluationPersistenceAdapter(EvaluationRepository(sessions)).save_case(
        a_trajectory_case()
    )
    run = await runs.save(a_run())
    result = a_scored_result(0.9, case_id=CASE_ID, run_id=run.identifier)
    await runs.save_result(result)
    repository = AnnotationRepository(sessions)
    adapter = AnnotationPersistenceAdapter(repository)
    labels = [
        Annotation(result.identifier, "accuracy", NOW, passed=True, comment="pass"),
        Annotation(result.identifier, "accuracy", NOW, passed=False, comment="fail"),
    ]
    await asyncio.gather(*(adapter.save(label) for label in labels))
    assert await adapter.find(result.identifier, "accuracy") in labels
    assert len(await adapter.list_for_run(run.identifier)) == 1
    assert await adapter.list_for_run(uuid4()) == []
    assert await adapter.list_annotated_run_ids(EVALUATION_ID) == [run.identifier]
    for score, passed in ((None, None), (2, True)):
        with pytest.raises(IntegrityError):
            await repository.upsert(
                AnnotationRecord(
                    result_id=result.identifier,
                    metric_id="accuracy",
                    score=score,
                    passed=passed,
                    updated_at=NOW,
                )
            )
        assert await adapter.find(result.identifier, "accuracy") in labels
    with pytest.raises(IntegrityError):
        await adapter.save(replace(labels[0], result_id=uuid4()))
    assert await adapter.delete(result.identifier, "accuracy") is True
    assert await adapter.delete(result.identifier, "accuracy") is False
    assert await adapter.find(result.identifier, "accuracy") is None

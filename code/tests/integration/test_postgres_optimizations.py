import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from evalscore.application.queries.optimizations import ListPromptOptimizationsQuery
from evalscore.application.queries.pagination import SortOrder
from evalscore.config import TraceSettings
from evalscore.domain.model.optimizations.prompt_optimization import (
    OPTIMIZATION_LEASE,
    OptimizationStatus,
)
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersionOrigin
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
from evalscore.infrastructure.adapters.output.optimizations.persistence.prompt_optimization_persistence_adapter import (  # noqa: E501
    PromptOptimizationPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.repositories.prompt_optimization_repository import (  # noqa: E501
    PromptOptimizationRepository,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.prompt_persistence_adapter import (  # noqa: E501
    PromptPersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.repositories.prompt_repository import (  # noqa: E501
    PromptRepository,
)
from tests.mothers.evaluations import NOW
from tests.mothers.optimizations import CANDIDATE, MESSAGES, an_optimization

pytestmark = pytest.mark.integration


@pytest.fixture
async def stores(integration_database):
    sessions = PostgresSessionProvider(integration_database)
    job = an_optimization()
    evaluations = EvaluationPersistenceAdapter(EvaluationRepository(sessions))
    await evaluations.save(job.source_run.snapshot)
    await evaluations.save_cases(list(job.source_run.case_snapshot))
    runs = EvaluationRunPersistenceAdapter(EvaluationRunRepository(sessions), TraceSettings())
    await runs.save(job.source_run)
    jobs = PromptOptimizationPersistenceAdapter(PromptOptimizationRepository(sessions))
    prompts = PromptPersistenceAdapter(PromptRepository(sessions))
    return jobs, prompts, job


async def test_roundtrip_pagination_order_and_filter(stores):
    jobs, prompts, job = stores
    assert await jobs.find_by_id(job.identifier) is None
    assert (await jobs.find_page(ListPromptOptimizationsQuery())).total == 0
    assert await jobs.create(job) == job
    later = replace(job, identifier=uuid4(), created_at=NOW + timedelta(seconds=1))
    await jobs.create(later)
    assert await jobs.find_by_id(job.identifier) == job
    page = await jobs.find_page(ListPromptOptimizationsQuery(limit=1))
    assert page.total == 2 and page.data[0].identifier == later.identifier
    page = await jobs.find_page(
        ListPromptOptimizationsQuery(offset=1, limit=1, order=SortOrder.ASC)
    )
    assert page.data[0].identifier == later.identifier
    assert (await jobs.find_page(ListPromptOptimizationsQuery(evaluation_id=uuid4()))).total == 0
    assert (
        await jobs.find_page(
            ListPromptOptimizationsQuery(evaluation_id=job.source_run.evaluation_id)
        )
    ).total == 2


async def test_claim_is_exclusive_and_candidates_publish_atomically(stores):
    jobs, prompts, job = stores
    await jobs.create(job)
    claims = await asyncio.gather(jobs.claim_next(NOW), jobs.claim_next(NOW))
    assert sum(c is not None for c in claims) == 1
    claimed = next(c for c in claims if c is not None)
    claimed.complete((CANDIDATE, MESSAGES), NOW + timedelta(seconds=1))
    finished = await jobs.finish(claimed, NOW, (CANDIDATE, MESSAGES))
    assert finished.status is OptimizationStatus.COMPLETED
    assert finished.changed_from_base == (True, False)
    assert (await prompts.find_by_id(job.identifier)).latest_version == 2
    for number, messages in enumerate((CANDIDATE, MESSAGES), 1):
        version = await prompts.find_version(job.identifier, number)
        assert version.messages == messages and version.origin is PromptVersionOrigin.OPTIMIZER
    assert await jobs.claim_next(NOW) is None
    # Retrying publication after success does not duplicate versions.
    assert await jobs.finish(claimed, NOW, (CANDIDATE, MESSAGES)) == finished


async def test_expired_claim_is_recovered_and_old_worker_cannot_publish(stores):
    jobs, prompts, job = stores
    await jobs.create(job)
    old = await jobs.claim_next(NOW)
    assert await jobs.claim_next(NOW + timedelta(seconds=1)) is None
    newer = await jobs.claim_next(NOW + OPTIMIZATION_LEASE)
    old.complete((CANDIDATE,), NOW + timedelta(seconds=1))
    result = await jobs.finish(old, NOW, (CANDIDATE,))
    assert result.status is OptimizationStatus.RUNNING
    assert result.updated_at == newer.updated_at
    assert await prompts.find_by_id(job.identifier) is None
    claimed_at = newer.updated_at
    newer.fail("safe failure", claimed_at + timedelta(seconds=1))
    assert (await jobs.finish(newer, claimed_at)).status is OptimizationStatus.FAILED
    assert await prompts.find_by_id(job.identifier) is None


async def test_publication_rolls_back_when_candidate_prompt_conflicts(stores):
    jobs, prompts, job = stores
    await jobs.create(job)
    claimed = await jobs.claim_next(NOW)
    other = Prompt(uuid4(), f"optimizer-{job.identifier}", None, 0, NOW, NOW)
    version = other.add_version(MESSAGES, PromptVersionOrigin.MANUAL, NOW)
    await prompts.save(other, version)
    claimed.complete((CANDIDATE,), NOW + timedelta(seconds=1))
    with pytest.raises(IntegrityError):
        await jobs.finish(claimed, NOW, (CANDIDATE,))
    assert (await jobs.find_by_id(job.identifier)).status is OptimizationStatus.RUNNING
    assert await prompts.find_by_id(job.identifier) is None

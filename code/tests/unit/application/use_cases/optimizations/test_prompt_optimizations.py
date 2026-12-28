import asyncio
from dataclasses import replace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from evalscore.application.commands.optimizations import (
    CreateOptimizationExperimentCommand,
    CreatePromptOptimizationCommand,
)
from evalscore.application.queries.optimizations import ListPromptOptimizationsQuery
from evalscore.application.services.availability import EvaluationAvailability
from evalscore.application.services.prompt_resolution import PinnedPrompt
from evalscore.application.use_cases.optimizations.create_optimization_experiment_use_case import (
    CreateOptimizationExperimentUseCase,
)
from evalscore.application.use_cases.optimizations.create_prompt_optimization_use_case import (
    CreatePromptOptimizationUseCase,
)
from evalscore.application.use_cases.optimizations.get_prompt_optimization_use_case import (
    GetPromptOptimizationUseCase,
)
from evalscore.application.use_cases.optimizations.list_prompt_optimizations_use_case import (
    ListPromptOptimizationsUseCase,
)
from evalscore.application.use_cases.optimizations.process_next_prompt_optimization_use_case import (  # noqa: E501
    ProcessNextPromptOptimizationUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.evaluations.scorecard import Scorecard
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.validation_error import ValidationError
from evalscore.domain.model.optimizations.prompt_optimization import OptimizationStatus
from tests.mothers.evaluations import NOW, a_deterministic_metric
from tests.mothers.experiments import a_failed_attempt, a_scored_result
from tests.mothers.optimizations import CANDIDATE, an_optimization


def create_dependencies():
    job = an_optimization()
    runs = AsyncMock(find_by_id=AsyncMock(return_value=job.source_run))
    runs.list_results.return_value = [
        a_scored_result(0.1, case_id=c.identifier, run_id=job.source_run.identifier)
        for c in job.source_run.case_snapshot[:2]
    ]
    jobs = AsyncMock()
    jobs.create.side_effect = lambda j: j
    clock = Mock(now=Mock(return_value=NOW))
    ids = Mock(new=Mock(return_value=job.identifier))
    return job, runs, jobs, CreatePromptOptimizationUseCase(runs, jobs, clock, ids)


async def test_creation_pins_evidence_and_selects_failed_cases():
    source, runs, jobs, use_case = create_dependencies()
    result = await use_case.execute(CreatePromptOptimizationCommand(source.source_run.identifier))
    assert result.training_case_ids == source.training_case_ids
    assert result.source_run is not source.source_run
    source.source_run.snapshot.name = "Edited later"
    assert result.source_run.snapshot.name != "Edited later"
    jobs.create.assert_awaited_once()


@pytest.mark.parametrize(
    "reason",
    [
        "missing",
        "running",
        "prompt",
        "judge",
        "metric",
        "duplicate",
        "empty",
        "passing",
        "errors",
        "one_case",
    ],
)
async def test_creation_rejects_unusable_evidence(reason):
    source, runs, jobs, use_case = create_dependencies()
    metric_ids = None
    if reason == "missing":
        runs.find_by_id.return_value = None
    if reason == "running":
        source.source_run.status = EvaluationRunStatus.RUNNING
    if reason == "prompt":
        source.source_run.prompt_snapshot = None
    if reason == "judge":
        source.source_run.snapshot.scorecard = Scorecard(None, (a_deterministic_metric(),))
    if reason == "metric":
        metric_ids = ("missing",)
    if reason == "duplicate":
        metric_ids = ("accuracy", "accuracy")
    if reason == "empty":
        metric_ids = ()
    if reason == "passing":
        runs.list_results.return_value = [
            a_scored_result(1.0, case_id=c.identifier) for c in source.source_run.case_snapshot
        ]
    if reason == "errors":
        runs.list_results.return_value = [
            a_failed_attempt(case_id=c.identifier) for c in source.source_run.case_snapshot
        ]
    if reason == "one_case":
        runs.list_results.return_value = runs.list_results.return_value[:1] * 2
    with pytest.raises(EntityNotFoundError if reason == "missing" else ValidationError):
        await use_case.execute(
            CreatePromptOptimizationCommand(source.source_run.identifier, metric_ids)
        )
    jobs.create.assert_not_awaited()


async def test_get_and_list_delegate_without_mutation():
    job = an_optimization()
    repo = AsyncMock(find_by_id=AsyncMock(return_value=job))
    assert await GetPromptOptimizationUseCase(repo).execute(job.identifier) is job
    query = ListPromptOptimizationsQuery()
    await ListPromptOptimizationsUseCase(repo).execute(query)
    repo.find_page.assert_awaited_once_with(query)
    repo.find_by_id.return_value = None
    with pytest.raises(EntityNotFoundError):
        await GetPromptOptimizationUseCase(repo).execute(job.identifier)


@pytest.mark.parametrize("outcome", ["empty", "success", "error", "timeout", "cancel", "invalid"])
async def test_worker_outcomes_and_safe_errors(outcome):
    job = an_optimization(OptimizationStatus.RUNNING)
    repo = AsyncMock(claim_next=AsyncMock(return_value=None if outcome == "empty" else job))
    repo.finish.side_effect = lambda j, *args: j
    optimizer = AsyncMock(optimize=AsyncMock(return_value=(CANDIDATE,)))
    errors = {
        "error": RuntimeError("SECRET provider body"),
        "timeout": TimeoutError(),
        "cancel": asyncio.CancelledError(),
    }
    if outcome in errors:
        optimizer.optimize.side_effect = errors[outcome]
    if outcome == "invalid":
        optimizer.optimize.return_value = ()
    worker = ProcessNextPromptOptimizationUseCase(repo, optimizer, Mock(now=Mock(return_value=NOW)))
    if outcome == "cancel":
        with pytest.raises(asyncio.CancelledError):
            await worker.execute()
        assert job.status is OptimizationStatus.FAILED
    else:
        result = await worker.execute()
        if outcome == "empty":
            assert result is None
            optimizer.optimize.assert_not_awaited()
            return
        assert result.status is (
            OptimizationStatus.COMPLETED if outcome == "success" else OptimizationStatus.FAILED
        )
        assert "SECRET" not in (result.error or "")
    repo.finish.assert_awaited_once()
    assert repo.finish.call_args.args[1] == NOW


async def test_experiment_uses_full_original_dataset_and_candidate_refs():
    job = an_optimization(OptimizationStatus.RUNNING)
    job.complete((CANDIDATE,), NOW)
    repo = AsyncMock(find_by_id=AsyncMock(return_value=job))
    experiments = AsyncMock()
    experiments.create.side_effect = lambda e, r: e
    prompts = AsyncMock()
    prompts.pin.side_effect = lambda e, c: PinnedPrompt(
        e, replace(job.source_run.prompt_snapshot, messages=CANDIDATE)
    )
    availability = AsyncMock(check=AsyncMock(return_value=EvaluationAvailability(checks=())))
    use_case = CreateOptimizationExperimentUseCase(
        repo,
        experiments,
        prompts,
        availability,
        Mock(now=Mock(return_value=NOW)),
        Mock(new=Mock(side_effect=uuid4)),
    )
    result = await use_case.execute(
        CreateOptimizationExperimentCommand(job.identifier, "Candidates")
    )
    assert result.baseline_variant == "baseline"
    runs = experiments.create.call_args.args[1]
    assert len(runs) == 2
    assert all(r.case_snapshot == job.source_run.case_snapshot for r in runs)
    assert runs[0].prompt_snapshot == job.source_run.prompt_snapshot
    assert runs[1].snapshot.target.prompt.prompt_id == str(job.identifier)
    assert runs[0].snapshot.target == job.source_run.snapshot.target
    assert runs[1].snapshot.scorecard == job.source_run.snapshot.scorecard
    prompts.pin.assert_awaited_once()


@pytest.mark.parametrize(
    "reason", ["missing", "pending", "no_candidates", "empty_name", "long_name", "repetitions"]
)
async def test_experiment_rejects_invalid_job_or_input(reason):
    job = an_optimization(OptimizationStatus.RUNNING)
    job.complete((CANDIDATE,), NOW)
    if reason == "pending":
        job.status = OptimizationStatus.PENDING
    if reason == "no_candidates":
        job.candidate_versions = ()
    repo = AsyncMock(find_by_id=AsyncMock(return_value=None if reason == "missing" else job))
    experiments = AsyncMock()
    use_case = CreateOptimizationExperimentUseCase(
        repo, experiments, AsyncMock(), AsyncMock(), Mock(), Mock()
    )
    name = " " if reason == "empty_name" else "x" * 256 if reason == "long_name" else "Candidates"
    with pytest.raises(EntityNotFoundError if reason == "missing" else ValidationError):
        await use_case.execute(
            CreateOptimizationExperimentCommand(
                job.identifier, name, 11 if reason == "repetitions" else 1
            )
        )
    experiments.create.assert_not_awaited()

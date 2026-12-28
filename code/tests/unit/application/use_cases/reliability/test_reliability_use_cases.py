from dataclasses import replace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from evalscore.application.commands.reliability import SetResultAnnotationCommand
from evalscore.application.use_cases.reliability.delete_result_annotation_use_case import (
    DeleteResultAnnotationUseCase,
)
from evalscore.application.use_cases.reliability.get_evaluation_run_calibration_use_case import (
    GetEvaluationRunCalibrationUseCase,
)
from evalscore.application.use_cases.reliability.get_evaluation_run_reliability_use_case import (
    GetEvaluationRunReliabilityUseCase,
)
from evalscore.application.use_cases.reliability.get_result_annotation_use_case import (
    GetResultAnnotationUseCase,
)
from evalscore.application.use_cases.reliability.set_result_annotation_use_case import (
    SetResultAnnotationUseCase,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.evaluation_run_not_completed_error import (
    EvaluationRunNotCompletedError,
)
from evalscore.domain.model.reliability.annotation import Annotation
from tests.mothers.application import FixedClock
from tests.mothers.evaluations import NOW, a_run
from tests.mothers.experiments import a_scored_result


@pytest.fixture
def repositories():
    run = replace(a_run(), status=EvaluationRunStatus.COMPLETED)
    result = a_scored_result(0.9, run_id=run.identifier)
    runs = AsyncMock()
    runs.find_by_id.return_value = run
    runs.find_result.return_value = result
    runs.list_results.return_value = [result]
    annotations = AsyncMock()
    annotations.list_for_run.return_value = []
    return run, result, runs, annotations


async def test_reports_use_snapshot_and_run_scoped_evidence(repositories):
    run, result, runs, annotations = repositories
    reliability = await GetEvaluationRunReliabilityUseCase(runs).execute(run.identifier)
    calibration = await GetEvaluationRunCalibrationUseCase(runs, annotations).execute(
        run.identifier
    )
    assert reliability.pass_at_k == 1
    assert calibration.metrics[0].metric_id == run.snapshot.scorecard.metrics[0].identifier
    annotations.list_for_run.assert_awaited_once_with(run.identifier)


async def test_annotation_replace_get_and_delete(repositories):
    run, result, runs, annotations = repositories
    annotation = Annotation(
        result.identifier, "accuracy", FixedClock().now(), passed=False, score=0.2
    )
    annotations.save.side_effect = lambda value: value
    annotations.find.return_value = annotation
    command = SetResultAnnotationCommand(run.identifier, result.identifier, "accuracy", False, 0.2)
    assert (
        await SetResultAnnotationUseCase(runs, annotations, FixedClock()).execute(command)
        == annotation
    )
    assert (
        await GetResultAnnotationUseCase(runs, annotations).execute(
            run.identifier, result.identifier, "accuracy"
        )
        == annotation
    )
    await DeleteResultAnnotationUseCase(runs, annotations).execute(
        run.identifier, result.identifier, "accuracy"
    )
    annotations.delete.assert_awaited_once_with(result.identifier, "accuracy")


@pytest.mark.parametrize("action", [GetResultAnnotationUseCase, DeleteResultAnnotationUseCase])
async def test_missing_annotation_returns_not_found(repositories, action):
    run, result, runs, annotations = repositories
    annotations.find.return_value = None
    annotations.delete.return_value = False
    with pytest.raises(EntityNotFoundError):
        await action(runs, annotations).execute(run.identifier, result.identifier, "accuracy")


@pytest.mark.parametrize("missing", ["run", "result", "metric"])
async def test_annotations_validate_ownership_and_metric_before_write(repositories, missing):
    run, result, runs, annotations = repositories
    if missing == "run":
        runs.find_by_id.return_value = None
    if missing == "result":
        runs.find_result.return_value = None
    command = SetResultAnnotationCommand(
        run.identifier, result.identifier, "unknown" if missing == "metric" else "accuracy", True
    )
    with pytest.raises(EntityNotFoundError):
        await SetResultAnnotationUseCase(runs, annotations, FixedClock()).execute(command)
    annotations.save.assert_not_awaited()


@pytest.mark.parametrize(
    "status", [s for s in EvaluationRunStatus if s is not EvaluationRunStatus.COMPLETED]
)
async def test_all_operations_require_completed_run(repositories, status):
    run, result, runs, annotations = repositories
    runs.find_by_id.return_value = replace(run, status=status)
    operations = [
        GetEvaluationRunReliabilityUseCase(runs).execute(run.identifier),
        GetEvaluationRunCalibrationUseCase(runs, annotations).execute(run.identifier),
        GetResultAnnotationUseCase(runs, annotations).execute(
            run.identifier, result.identifier, "accuracy"
        ),
        DeleteResultAnnotationUseCase(runs, annotations).execute(
            run.identifier, result.identifier, "accuracy"
        ),
        SetResultAnnotationUseCase(runs, annotations, FixedClock()).execute(
            SetResultAnnotationCommand(run.identifier, result.identifier, "accuracy", True)
        ),
    ]
    for operation in operations:
        with pytest.raises(EvaluationRunNotCompletedError):
            await operation


async def test_evaluation_calibration_excludes_changed_scorecards_and_unfinished_runs(repositories):
    from evalscore.application.use_cases.reliability.get_evaluation_calibration_use_case import (
        GetEvaluationCalibrationUseCase,
    )

    run, result, runs, annotations = repositories
    evaluations = AsyncMock()
    evaluations.find_by_id.return_value = run.snapshot
    changed_id, unfinished_id = uuid4(), uuid4()
    changed_scorecard = replace(
        run.snapshot.scorecard, metrics=(replace(run.snapshot.scorecard.metrics[0], threshold=0.1),)
    )
    variants = {
        run.identifier: run,
        changed_id: replace(
            run, identifier=changed_id, snapshot=replace(run.snapshot, scorecard=changed_scorecard)
        ),
        unfinished_id: replace(run, identifier=unfinished_id, status=EvaluationRunStatus.RUNNING),
    }
    runs.find_by_id.side_effect = variants.get
    annotations.list_annotated_run_ids.return_value = list(variants)
    annotations.list_for_run.return_value = [
        Annotation(result.identifier, "accuracy", NOW, passed=True)
    ]
    report = await GetEvaluationCalibrationUseCase(evaluations, runs, annotations).execute(
        run.evaluation_id
    )
    assert report.run_ids == (run.identifier,)
    assert report.excluded_run_ids == (changed_id, unfinished_id)
    assert report.metrics[0].labeled_pairs == 1
    runs.list_results.assert_awaited_once_with(run.identifier)

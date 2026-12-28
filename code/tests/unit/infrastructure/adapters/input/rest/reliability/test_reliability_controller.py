from dataclasses import replace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from avh_evalscore_server.models.annotation_request import AnnotationRequest

from evalscore.application.commands.reliability import SetResultAnnotationCommand
from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.domain.model.reliability.calibration import EvaluationCalibration, build_calibration
from evalscore.domain.model.reliability.reliability import build_reliability
from evalscore.infrastructure.adapters.input.rest.reliability import reliability_controller
from tests.mothers.evaluations import NOW, a_scorecard
from tests.mothers.experiments import a_scored_result


@pytest.fixture
def controller(monkeypatch):
    ports = {}

    def inject(port):
        return ports.setdefault(port.__name__, AsyncMock())

    monkeypatch.setattr(reliability_controller, "get_injector", lambda: Mock(inject=inject))
    return reliability_controller.ReliabilityController(), ports


async def test_reports_keep_nulls_counts_and_uuid_aliases(controller):
    api, ports = controller
    run_id = uuid4()
    result = a_scored_result(0.9)
    annotation = Annotation(result.identifier, "accuracy", NOW, passed=False, score=0.1)
    calibration = build_calibration(run_id, a_scorecard(), [result], [annotation])
    ports["GetEvaluationRunCalibrationPort"].execute.return_value = calibration
    ports["GetEvaluationRunReliabilityPort"].execute.return_value = build_reliability(
        run_id, [result], 1
    )
    ports["GetEvaluationCalibrationPort"].execute.return_value = EvaluationCalibration(
        run_id, (run_id,), (), calibration.metrics
    )
    report = (await api.get_evaluation_run_calibration(run_id)).model_dump(
        mode="json", by_alias=True
    )
    assert report["runId"] == str(run_id)
    assert report["metrics"][0]["confusion"]["falsePositive"] == 1
    assert report["metrics"][0]["spearman"] is None
    reliability = await api.get_evaluation_run_reliability(run_id, 1)
    assert reliability.cases[0].passed == 1
    assert reliability.pass_at_k == 1
    aggregate = await api.get_evaluation_calibration(run_id)
    assert aggregate.metrics == (await api.get_evaluation_run_calibration(run_id)).metrics
    ports["GetEvaluationRunReliabilityPort"].execute.assert_awaited_once_with(run_id, 1)
    ports["GetEvaluationCalibrationPort"].execute.assert_awaited_once_with(run_id)


async def test_annotations_preserve_false_zero_comment_and_delete_command(controller):
    api, ports = controller
    run_id, result_id = uuid4(), uuid4()
    annotation = Annotation(result_id, "accuracy", NOW, passed=False, score=0, comment="Human")
    ports["SetResultAnnotationPort"].execute.return_value = annotation
    ports["GetResultAnnotationPort"].execute.return_value = annotation
    request = AnnotationRequest(passed=False, score=0, comment="Human")
    response = await api.set_result_annotation(run_id, result_id, "accuracy", request)
    assert response.passed is False and response.score == 0
    assert await api.get_result_annotation(run_id, result_id, "accuracy") == response
    ports["SetResultAnnotationPort"].execute.assert_awaited_once_with(
        SetResultAnnotationCommand(run_id, result_id, "accuracy", False, 0, "Human")
    )
    assert await api.delete_result_annotation(run_id, result_id, "accuracy") is None
    ports["DeleteResultAnnotationPort"].execute.assert_awaited_once_with(
        run_id, result_id, "accuracy"
    )
    ports["SetResultAnnotationPort"].execute.return_value = replace(
        annotation, passed=None, comment=None
    )
    response = await api.set_result_annotation(
        run_id, result_id, "accuracy", AnnotationRequest(score=0)
    )
    assert response.passed is None and response.comment is None

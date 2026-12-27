from unittest.mock import AsyncMock, Mock

import pytest

from evalscore.application.ports.input.comparisons.compare_evaluation_run_port import (
    CompareEvaluationRunPort,
)
from evalscore.application.ports.input.comparisons.delete_evaluation_baseline_port import (
    DeleteEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.delete_gate_policy_port import (
    DeleteGatePolicyPort,
)
from evalscore.application.ports.input.comparisons.get_evaluation_baseline_port import (
    GetEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.get_evaluation_run_gate_port import (
    GetEvaluationRunGatePort,
)
from evalscore.application.ports.input.comparisons.get_gate_policy_port import GetGatePolicyPort
from evalscore.application.ports.input.comparisons.set_evaluation_baseline_port import (
    SetEvaluationBaselinePort,
)
from evalscore.application.ports.input.comparisons.set_gate_policy_port import SetGatePolicyPort
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.infrastructure.adapters.input.rest.comparisons import comparisons_controller
from tests.mothers.evaluations import EVALUATION_ID, NOW, RUN_ID


@pytest.fixture
def controller(monkeypatch, mocker):
    baseline = EvaluationBaseline(EVALUATION_ID, RUN_ID, NOW)
    policy = GatePolicy(EVALUATION_ID, 0.8, None, None, ("accuracy",), GateErrorPolicy.FAIL, NOW)
    ports = {
        GetEvaluationBaselinePort: Mock(execute=AsyncMock(return_value=baseline)),
        SetEvaluationBaselinePort: Mock(execute=AsyncMock(return_value=baseline)),
        DeleteEvaluationBaselinePort: Mock(execute=AsyncMock()),
        GetGatePolicyPort: Mock(execute=AsyncMock(return_value=policy)),
        SetGatePolicyPort: Mock(execute=AsyncMock(return_value=policy)),
        DeleteGatePolicyPort: Mock(execute=AsyncMock()),
        CompareEvaluationRunPort: Mock(execute=AsyncMock()),
        GetEvaluationRunGatePort: Mock(execute=AsyncMock()),
    }
    monkeypatch.setattr(
        comparisons_controller,
        "get_injector",
        lambda: mocker.Mock(inject=lambda port: ports[port]),
    )
    return comparisons_controller.ComparisonsController(), ports


async def test_comparison_controller_deletes_baseline_and_policy(controller) -> None:
    instance, ports = controller
    await instance.delete_evaluation_baseline(EVALUATION_ID)
    await instance.delete_evaluation_gate_policy(EVALUATION_ID)
    ports[DeleteEvaluationBaselinePort].execute.assert_awaited_once_with(EVALUATION_ID)
    ports[DeleteGatePolicyPort].execute.assert_awaited_once_with(EVALUATION_ID)


async def test_comparison_controller_reads_baseline_and_policy(controller) -> None:
    instance, ports = controller
    assert (await instance.get_evaluation_baseline(EVALUATION_ID)).run_id == RUN_ID
    assert (await instance.get_evaluation_gate_policy(EVALUATION_ID)).min_pass_rate == 0.8
    ports[GetEvaluationBaselinePort].execute.assert_awaited_once_with(EVALUATION_ID)
    ports[GetGatePolicyPort].execute.assert_awaited_once_with(EVALUATION_ID)

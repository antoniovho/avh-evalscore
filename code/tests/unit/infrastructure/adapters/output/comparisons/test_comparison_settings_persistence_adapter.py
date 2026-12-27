from unittest.mock import AsyncMock, Mock

from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from evalscore.infrastructure.adapters.output.comparisons.persistence.comparison_settings_persistence_adapter import (  # noqa: E501
    EvaluationBaselinePersistenceAdapter,
    GatePolicyPersistenceAdapter,
)
from tests.mothers.evaluations import EVALUATION_ID, NOW, RUN_ID


async def test_baseline_adapter_delegates_find_save_and_delete() -> None:
    baseline = EvaluationBaseline(EVALUATION_ID, RUN_ID, NOW)
    repository = Mock(
        find=AsyncMock(return_value=None),
        upsert=AsyncMock(return_value=None),
        delete=AsyncMock(return_value=True),
    )
    repository.upsert.return_value = None
    adapter = EvaluationBaselinePersistenceAdapter(repository)
    assert await adapter.find(EVALUATION_ID) is None
    repository.upsert.return_value = Mock(
        evaluation_id=EVALUATION_ID, run_id=RUN_ID, updated_at=NOW
    )
    assert await adapter.save(baseline) == baseline
    assert await adapter.delete(EVALUATION_ID)


async def test_gate_policy_adapter_delegates_find_save_and_delete() -> None:
    policy = GatePolicy(EVALUATION_ID, 0.8, None, None, ("accuracy",), GateErrorPolicy.FAIL, NOW)
    repository = Mock(find=AsyncMock(return_value=None), delete=AsyncMock(return_value=False))
    repository.upsert = AsyncMock(
        return_value=Mock(
            evaluation_id=EVALUATION_ID,
            min_pass_rate=0.8,
            max_score_drop=None,
            max_cost_increase=None,
            required_metrics=["accuracy"],
            error_policy="FAIL",
            updated_at=NOW,
        )
    )
    adapter = GatePolicyPersistenceAdapter(repository)
    assert await adapter.find(EVALUATION_ID) is None
    assert await adapter.save(policy) == policy
    assert not await adapter.delete(EVALUATION_ID)

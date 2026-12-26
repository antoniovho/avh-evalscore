from dataclasses import replace
from uuid import UUID

from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GateErrorPolicy, GatePolicy
from tests.mothers.evaluations import EVALUATION_ID, NOW
from tests.mothers.experiments import RUN_IDS


def a_gate_policy(**changes) -> GatePolicy:
    return replace(
        GatePolicy(EVALUATION_ID, 0.8, None, None, (), GateErrorPolicy.FAIL, NOW), **changes
    )


def a_baseline() -> EvaluationBaseline:
    return EvaluationBaseline(EVALUATION_ID, RUN_IDS["base"], NOW)


class InMemoryComparisonSettings[T: EvaluationBaseline | GatePolicy]:
    def __init__(self) -> None:
        self.values: dict[UUID, T] = {}

    async def find(self, evaluation_id: UUID) -> T | None:
        return self.values.get(evaluation_id)

    async def save(self, value: T) -> T:
        self.values[value.evaluation_id] = value
        return value

    async def delete(self, evaluation_id: UUID) -> bool:
        return self.values.pop(evaluation_id, None) is not None

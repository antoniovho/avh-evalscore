"""Application persistence adapters for evaluation baselines and gate policies."""

from uuid import UUID

from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.comparisons.gate_policy_repository_port import (  # noqa: E501
    GatePolicyRepositoryPort,
)
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.comparisons.gate_policy import GatePolicy
from evalscore.infrastructure.adapters.output.comparisons.persistence.mappers.comparison_persistence_mapper import (  # noqa: E501
    baseline_from_record,
    baseline_to_record,
    gate_policy_from_record,
    gate_policy_to_record,
)
from evalscore.infrastructure.adapters.output.comparisons.persistence.repositories.comparison_settings_repository import (  # noqa: E501
    EvaluationBaselineRepository,
    GatePolicyRepository,
)


class EvaluationBaselinePersistenceAdapter(EvaluationBaselineRepositoryPort):
    """Adapt the evaluation baseline port to its PostgreSQL repository."""

    def __init__(self, repository: EvaluationBaselineRepository) -> None:
        self._repository = repository

    async def find(self, evaluation_id: UUID) -> EvaluationBaseline | None:
        record = await self._repository.find(evaluation_id)
        return baseline_from_record(record) if record is not None else None

    async def save(self, baseline: EvaluationBaseline) -> EvaluationBaseline:
        return baseline_from_record(await self._repository.upsert(baseline_to_record(baseline)))

    async def delete(self, evaluation_id: UUID) -> bool:
        return await self._repository.delete(evaluation_id)


class GatePolicyPersistenceAdapter(GatePolicyRepositoryPort):
    """Adapt the gate policy port to its PostgreSQL repository."""

    def __init__(self, repository: GatePolicyRepository) -> None:
        self._repository = repository

    async def find(self, evaluation_id: UUID) -> GatePolicy | None:
        record = await self._repository.find(evaluation_id)
        return gate_policy_from_record(record) if record is not None else None

    async def save(self, policy: GatePolicy) -> GatePolicy:
        return gate_policy_from_record(await self._repository.upsert(gate_policy_to_record(policy)))

    async def delete(self, evaluation_id: UUID) -> bool:
        return await self._repository.delete(evaluation_id)

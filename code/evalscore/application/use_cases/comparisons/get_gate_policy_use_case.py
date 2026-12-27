from uuid import UUID

from evalscore.application.ports.input.comparisons.get_gate_policy_port import GetGatePolicyPort
from evalscore.application.ports.output.persistence.comparisons.gate_policy_repository_port import (  # noqa: E501
    GatePolicyRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.use_cases.comparisons.lookups import require_evaluation
from evalscore.domain.model.comparisons.gate_policy import GatePolicy
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetGatePolicyUseCase(GetGatePolicyPort):
    """Return the gate policy of an evaluation."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        gate_policy_repository: GatePolicyRepositoryPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._gate_policy_repository = gate_policy_repository

    async def execute(self, evaluation_id: UUID) -> GatePolicy:
        """Return the policy, or raise when the evaluation or its policy is missing."""
        await require_evaluation(self._evaluation_repository, evaluation_id)
        policy = await self._gate_policy_repository.find(evaluation_id)
        if policy is None:
            raise EntityNotFoundError("gate policy", str(evaluation_id))
        return policy

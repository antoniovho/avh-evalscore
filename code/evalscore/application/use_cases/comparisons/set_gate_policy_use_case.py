from evalscore.application.commands.comparisons import SetGatePolicyCommand
from evalscore.application.ports.input.comparisons.set_gate_policy_port import SetGatePolicyPort
from evalscore.application.ports.output.persistence.comparisons.gate_policy_repository_port import (  # noqa: E501
    GatePolicyRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.comparisons.lookups import require_evaluation
from evalscore.domain.model.comparisons.gate_policy import GatePolicy
from evalscore.domain.model.exceptions.validation_error import ValidationError


class SetGatePolicyUseCase(SetGatePolicyPort):
    """Create or replace the gate policy of an evaluation."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        gate_policy_repository: GatePolicyRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._gate_policy_repository = gate_policy_repository
        self._clock = clock

    async def execute(self, command: SetGatePolicyCommand) -> GatePolicy:
        """Store the policy after checking its required metrics are in the scorecard."""
        evaluation = await require_evaluation(self._evaluation_repository, command.evaluation_id)
        policy = GatePolicy(
            evaluation_id=command.evaluation_id,
            min_pass_rate=command.min_pass_rate,
            max_score_drop=command.max_score_drop,
            max_cost_increase=command.max_cost_increase,
            required_metrics=command.required_metrics,
            error_policy=command.error_policy,
            updated_at=self._clock.now(),
        )
        known = {metric.identifier for metric in evaluation.scorecard.metrics}
        unknown = [metric_id for metric_id in policy.required_metrics if metric_id not in known]
        if unknown:
            raise ValidationError(
                f"required metrics are not in the evaluation scorecard: {', '.join(unknown)}"
            )
        return await self._gate_policy_repository.save(policy)

from collections.abc import Sequence
from uuid import UUID

from evalscore.application.ports.input.comparisons.get_evaluation_run_gate_port import (
    GetEvaluationRunGatePort,
)
from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.comparisons.gate_policy_repository_port import (  # noqa: E501
    GatePolicyRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.use_cases.comparisons.lookups import require_completed, require_run
from evalscore.domain.model.comparisons.gate import GateVerdict, evaluate_gate
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError


class GetEvaluationRunGateUseCase(GetEvaluationRunGatePort):
    """Check a run against the gate policy of its evaluation and its stored baseline."""

    def __init__(
        self,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        baseline_repository: EvaluationBaselineRepositoryPort,
        gate_policy_repository: GatePolicyRepositoryPort,
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository
        self._baseline_repository = baseline_repository
        self._gate_policy_repository = gate_policy_repository

    async def execute(self, run_id: UUID) -> GateVerdict:
        """Return the verdict; relative rules are skipped when no baseline is set."""
        run = await require_run(self._evaluation_run_repository, run_id)
        policy = await self._gate_policy_repository.find(run.evaluation_id)
        if policy is None:
            raise EntityNotFoundError("gate policy", str(run.evaluation_id))
        require_completed(run)
        baseline = await self._baseline_repository.find(run.evaluation_id)
        baseline_results: Sequence[EvaluationResult] = ()
        if baseline is not None:
            baseline_results = await self._evaluation_run_repository.list_results(baseline.run_id)
        return evaluate_gate(
            policy,
            run.identifier,
            await self._evaluation_run_repository.list_results(run.identifier),
            baseline.run_id if baseline is not None else None,
            baseline_results,
        )

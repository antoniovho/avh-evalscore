import asyncio
from dataclasses import replace

from evalscore.application.ports.input.comparisons.compare_evaluation_run_port import (
    CompareEvaluationRunPort,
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
from evalscore.application.queries.comparisons import CompareEvaluationRunQuery
from evalscore.application.use_cases.comparisons.lookups import require_completed, require_run
from evalscore.domain.model.comparisons.gate import evaluate_gate
from evalscore.domain.model.comparisons.run_comparison import RunComparison, compare_runs
from evalscore.domain.model.exceptions.validation_error import ValidationError


class CompareEvaluationRunUseCase(CompareEvaluationRunPort):
    """Compare a run with an explicit baseline run or with the evaluation baseline."""

    def __init__(
        self,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        baseline_repository: EvaluationBaselineRepositoryPort,
        gate_policy_repository: GatePolicyRepositoryPort,
    ) -> None:
        self._evaluation_run_repository = evaluation_run_repository
        self._baseline_repository = baseline_repository
        self._gate_policy_repository = gate_policy_repository

    async def execute(self, query: CompareEvaluationRunQuery) -> RunComparison:
        """Return the comparison, including the gate verdict when a policy exists."""
        run = await require_run(self._evaluation_run_repository, query.run_id)
        baseline_run_id = query.baseline_run_id
        if baseline_run_id is None:
            baseline = await self._baseline_repository.find(run.evaluation_id)
            if baseline is None:
                raise ValidationError(
                    f"evaluation '{run.evaluation_id}' has no baseline; select a baseline run"
                )
            baseline_run_id = baseline.run_id
        baseline_run = await require_run(self._evaluation_run_repository, baseline_run_id)
        if baseline_run.evaluation_id != run.evaluation_id:
            raise ValidationError(
                f"baseline run '{baseline_run.identifier}' belongs to another evaluation"
            )
        require_completed(run)
        require_completed(baseline_run)
        results = await self._evaluation_run_repository.list_results(run.identifier)
        baseline_results = await self._evaluation_run_repository.list_results(
            baseline_run.identifier
        )
        # Bootstrap resampling is CPU bound; keep it off the event loop.
        comparison = await asyncio.to_thread(
            compare_runs, run.identifier, results, baseline_run.identifier, baseline_results
        )
        policy = await self._gate_policy_repository.find(run.evaluation_id)
        if policy is None:
            return comparison
        return replace(
            comparison,
            gate=evaluate_gate(
                policy, run.identifier, results, baseline_run.identifier, baseline_results
            ),
        )

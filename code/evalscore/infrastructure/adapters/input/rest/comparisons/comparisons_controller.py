"""Controller implementing the generated comparisons API."""

from avh_evalscore_server.apis.comparisons_api_base import BaseComparisonsApi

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
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.comparisons.comparison_mapper import (
    ComparisonRestMapper,
)


class ComparisonsController(BaseComparisonsApi):
    """Delegate generated comparison endpoints to comparison use cases."""

    def __init__(self) -> None:
        injector = get_injector()
        self._get_baseline = injector.inject(GetEvaluationBaselinePort)
        self._set_baseline = injector.inject(SetEvaluationBaselinePort)
        self._delete_baseline = injector.inject(DeleteEvaluationBaselinePort)
        self._get_gate_policy = injector.inject(GetGatePolicyPort)
        self._set_gate_policy = injector.inject(SetGatePolicyPort)
        self._delete_gate_policy = injector.inject(DeleteGatePolicyPort)
        self._compare = injector.inject(CompareEvaluationRunPort)
        self._gate = injector.inject(GetEvaluationRunGatePort)

    async def get_evaluation_baseline(
        self,
        evaluationId,  # NOSONAR
    ):
        return ComparisonRestMapper.to_baseline(await self._get_baseline.execute(evaluationId))

    async def set_evaluation_baseline(
        self,
        evaluationId,  # NOSONAR
        set_evaluation_baseline_request,
    ):
        command = ComparisonRestMapper.to_set_baseline_command(
            evaluationId, set_evaluation_baseline_request
        )
        return ComparisonRestMapper.to_baseline(await self._set_baseline.execute(command))

    async def delete_evaluation_baseline(
        self,
        evaluationId,  # NOSONAR
    ):
        await self._delete_baseline.execute(evaluationId)

    async def get_evaluation_gate_policy(
        self,
        evaluationId,  # NOSONAR
    ):
        return ComparisonRestMapper.to_gate_policy(
            await self._get_gate_policy.execute(evaluationId)
        )

    async def set_evaluation_gate_policy(
        self,
        evaluationId,  # NOSONAR
        gate_policy_request,
    ):
        command = ComparisonRestMapper.to_set_gate_policy_command(evaluationId, gate_policy_request)
        return ComparisonRestMapper.to_gate_policy(await self._set_gate_policy.execute(command))

    async def delete_evaluation_gate_policy(
        self,
        evaluationId,  # NOSONAR
    ):
        await self._delete_gate_policy.execute(evaluationId)

    async def compare_evaluation_run(
        self,
        runId,  # NOSONAR
        baseline_run_id,
    ):
        query = ComparisonRestMapper.to_compare_query(runId, baseline_run_id)
        return ComparisonRestMapper.to_run_comparison(await self._compare.execute(query))

    async def get_evaluation_run_gate(
        self,
        runId,  # NOSONAR
    ):
        return ComparisonRestMapper.to_gate_verdict(await self._gate.execute(runId))

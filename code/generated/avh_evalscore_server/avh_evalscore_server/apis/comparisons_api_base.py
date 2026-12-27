# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Any, Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_baseline import EvaluationBaseline
from avh_evalscore_server.models.gate_policy import GatePolicy
from avh_evalscore_server.models.gate_policy_request import GatePolicyRequest
from avh_evalscore_server.models.gate_verdict import GateVerdict
from avh_evalscore_server.models.run_comparison import RunComparison
from avh_evalscore_server.models.set_evaluation_baseline_request import SetEvaluationBaselineRequest
from avh_evalscore_server.security_api import get_token_bearerAuth

class BaseComparisonsApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseComparisonsApi.subclasses = BaseComparisonsApi.subclasses + (cls,)
    async def get_evaluation_baseline(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
    ) -> EvaluationBaseline:
        """Returns the reference run of an evaluation; 404 when none is set."""
        ...


    async def set_evaluation_baseline(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        set_evaluation_baseline_request: SetEvaluationBaselineRequest,
    ) -> EvaluationBaseline:
        """Sets a run of the evaluation as its baseline. Returns 404 when the run does not exist, 409 when it is not COMPLETED and 422 when it belongs to another evaluation."""
        ...


    async def delete_evaluation_baseline(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
    ) -> None:
        """Removes the baseline of an evaluation; 404 when none is set."""
        ...


    async def get_evaluation_gate_policy(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
    ) -> GatePolicy:
        """Returns the quality gate of an evaluation; 404 when none is set."""
        ...


    async def set_evaluation_gate_policy(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
        gate_policy_request: GatePolicyRequest,
    ) -> GatePolicy:
        """Creates or replaces the quality gate of an evaluation. Returns 422 when no rule is set or a required metric is not in the current scorecard."""
        ...


    async def delete_evaluation_gate_policy(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
    ) -> None:
        """Removes the quality gate of an evaluation; 404 when none is set."""
        ...


    async def compare_evaluation_run(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        baseline_run_id: Annotated[Optional[Annotated[UUID, Field()]], Field(description="Run used as the reference. When omitted, the baseline run of the evaluation is used; 422 is returned if the evaluation has no baseline.")]
,
    ) -> RunComparison:
        """Compares a run with another run of the same evaluation, by default its baseline. Returns 409 when either run is not COMPLETED and 422 when there is no baseline or the baseline belongs to another evaluation."""
        ...


    async def get_evaluation_run_gate(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
    ) -> GateVerdict:
        """Checks a run against the gate policy of its evaluation, using the evaluation baseline for relative rules. Returns 404 when the evaluation has no gate policy and 409 when the run is not COMPLETED. Relative rules are SKIPPED without a usable baseline."""
        ...

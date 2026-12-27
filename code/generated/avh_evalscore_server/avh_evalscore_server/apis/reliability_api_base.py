# coding: utf-8

from typing import ClassVar, Dict, List, Tuple  # noqa: F401
from typing import Optional
from typing_extensions import Annotated
from pydantic import Field

from pydantic import Field
from typing import Any, Optional
from typing_extensions import Annotated
from uuid import UUID
from avh_evalscore_server.models.annotation import Annotation
from avh_evalscore_server.models.annotation_request import AnnotationRequest
from avh_evalscore_server.models.error_details import ErrorDetails
from avh_evalscore_server.models.evaluation_calibration import EvaluationCalibration
from avh_evalscore_server.models.run_calibration import RunCalibration
from avh_evalscore_server.models.run_reliability import RunReliability
from avh_evalscore_server.security_api import get_token_bearerAuth

class BaseReliabilityApi:
    subclasses: ClassVar[Tuple] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseReliabilityApi.subclasses = BaseReliabilityApi.subclasses + (cls,)
    async def get_evaluation_calibration(
        self,
        evaluationId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation.")]
,
    ) -> EvaluationCalibration:
        """Aggregate current human annotations from COMPLETED runs whose immutable scorecard equals the current evaluation scorecard. Excluded historical run IDs are returned explicitly. Unknown evaluation returns 404. No annotations produces empty statistics for every configured metric. Suggestions never change the scorecard."""
        ...


    async def get_evaluation_run_reliability(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        k: Annotated[Optional[Annotated[int, Field(le=100, ge=1)]], Field(description="Number of attempts sampled without replacement per case.")],
    ) -> RunReliability:
        """Requires COMPLETED (otherwise 409). Unknown run returns 404. Errors count as failures. No clamping of k; insufficient attempts return 422."""
        ...


    async def get_evaluation_run_calibration(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
    ) -> RunCalibration:
        """Requires COMPLETED (otherwise 409). Unknown run returns 404. Uses the immutable scorecard and judge verdicts. Threshold suggestions do not modify the evaluation."""
        ...


    async def get_result_annotation(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
,
        metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
,
    ) -> Annotation:
        """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404."""
        ...


    async def set_result_annotation(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
,
        metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
,
        annotation_request: AnnotationRequest,
    ) -> Annotation:
        """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. At least one non-null passed or score is required (422). One current annotation per result and metric; last write wins."""
        ...


    async def delete_result_annotation(
        self,
        runId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation run.")]
,
        resultId: Annotated[Annotated[UUID, Field()], Field(description="UUID of the evaluation result attempt.")]
,
        metricId: Annotated[Annotated[str, Field(strict=True, min_length=1, max_length=100)], Field(description="Metric identifier in the result.")]
,
    ) -> None:
        """Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404."""
        ...

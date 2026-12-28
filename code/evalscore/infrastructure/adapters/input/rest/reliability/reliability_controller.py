"""Generated reliability API implemented through application input ports."""

from avh_evalscore_server.apis.reliability_api_base import BaseReliabilityApi

from evalscore.application.ports.input.reliability.delete_result_annotation_port import (
    DeleteResultAnnotationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_calibration_port import (
    GetEvaluationCalibrationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_run_calibration_port import (
    GetEvaluationRunCalibrationPort,
)
from evalscore.application.ports.input.reliability.get_evaluation_run_reliability_port import (
    GetEvaluationRunReliabilityPort,
)
from evalscore.application.ports.input.reliability.get_result_annotation_port import (
    GetResultAnnotationPort,
)
from evalscore.application.ports.input.reliability.set_result_annotation_port import (
    SetResultAnnotationPort,
)
from evalscore.bootstrap.container import get_injector
from evalscore.infrastructure.adapters.input.rest.reliability.reliability_mapper import (
    ReliabilityRestMapper,
)


class ReliabilityController(BaseReliabilityApi):
    def __init__(self) -> None:
        injector = get_injector()
        self._evaluation_calibration = injector.inject(GetEvaluationCalibrationPort)
        self._reliability = injector.inject(GetEvaluationRunReliabilityPort)
        self._calibration = injector.inject(GetEvaluationRunCalibrationPort)
        self._get_annotation = injector.inject(GetResultAnnotationPort)
        self._set_annotation = injector.inject(SetResultAnnotationPort)
        self._delete_annotation = injector.inject(DeleteResultAnnotationPort)

    async def get_evaluation_run_reliability(self, runId, k):  # NOSONAR
        return ReliabilityRestMapper.to_reliability(await self._reliability.execute(runId, k))

    async def get_evaluation_run_calibration(self, runId):  # NOSONAR
        return ReliabilityRestMapper.to_calibration(await self._calibration.execute(runId))

    async def get_result_annotation(self, runId, resultId, metricId):  # NOSONAR
        return ReliabilityRestMapper.to_annotation(
            await self._get_annotation.execute(runId, resultId, metricId)
        )

    async def set_result_annotation(self, runId, resultId, metricId, annotation_request):  # NOSONAR
        command = ReliabilityRestMapper.to_command(runId, resultId, metricId, annotation_request)
        return ReliabilityRestMapper.to_annotation(await self._set_annotation.execute(command))

    async def delete_result_annotation(self, runId, resultId, metricId):  # NOSONAR
        await self._delete_annotation.execute(runId, resultId, metricId)

    async def get_evaluation_calibration(self, evaluationId):  # NOSONAR
        return ReliabilityRestMapper.to_evaluation_calibration(
            await self._evaluation_calibration.execute(evaluationId)
        )

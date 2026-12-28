"""Translate reliability boundaries to generated API models."""

from uuid import UUID

from avh_evalscore_server.models.annotation import Annotation as ApiAnnotation
from avh_evalscore_server.models.annotation_request import AnnotationRequest
from avh_evalscore_server.models.evaluation_calibration import (
    EvaluationCalibration as ApiEvaluationCalibration,
)
from avh_evalscore_server.models.metric_calibration import MetricCalibration as ApiMetricCalibration
from avh_evalscore_server.models.run_calibration import RunCalibration as ApiRunCalibration
from avh_evalscore_server.models.run_reliability import RunReliability as ApiRunReliability

from evalscore.application.commands.reliability import SetResultAnnotationCommand
from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.domain.model.reliability.calibration import (
    EvaluationCalibration,
    MetricCalibration,
    RunCalibration,
)
from evalscore.domain.model.reliability.reliability import RunReliability


class ReliabilityRestMapper:
    @staticmethod
    def to_command(
        run_id: UUID, result_id: UUID, metric_id: str, request: AnnotationRequest
    ) -> SetResultAnnotationCommand:
        return SetResultAnnotationCommand(
            run_id, result_id, metric_id, request.passed, request.score, request.comment
        )

    @staticmethod
    def to_annotation(annotation: Annotation) -> ApiAnnotation:
        return ApiAnnotation(
            resultId=annotation.result_id,
            metricId=annotation.metric_id,
            updatedAt=annotation.updated_at,
            passed=annotation.passed,
            score=annotation.score,
            comment=annotation.comment,
        )

    @staticmethod
    def to_reliability(report: RunReliability) -> ApiRunReliability:
        return ApiRunReliability.from_dict(
            {
                "runId": report.run_id,
                "k": report.k,
                "passAtK": report.pass_at_k,
                "passHatK": report.pass_hat_k,
                "cases": [
                    {
                        "caseId": case.case_id,
                        "attempts": case.attempts,
                        "passed": case.passed,
                        "passAtK": case.pass_at_k,
                        "passHatK": case.pass_hat_k,
                    }
                    for case in report.cases
                ],
            }
        )

    @staticmethod
    def to_calibration(report: RunCalibration) -> ApiRunCalibration:
        return ApiRunCalibration(
            runId=report.run_id, metrics=[metric_to_api(metric) for metric in report.metrics]
        )

    @staticmethod
    def to_evaluation_calibration(report: EvaluationCalibration) -> ApiEvaluationCalibration:
        return ApiEvaluationCalibration(
            evaluationId=report.evaluation_id,
            runIds=list(report.run_ids),
            excludedRunIds=list(report.excluded_run_ids),
            metrics=[metric_to_api(metric) for metric in report.metrics],
        )


def metric_to_api(metric: MetricCalibration) -> ApiMetricCalibration:
    return ApiMetricCalibration.from_dict(
        {
            "metricId": metric.metric_id,
            "annotations": metric.annotations,
            "labeledPairs": metric.labeled_pairs,
            "scoredPairs": metric.scored_pairs,
            "excluded": metric.excluded,
            "confusion": {
                "truePositive": metric.confusion.true_positive,
                "falsePositive": metric.confusion.false_positive,
                "trueNegative": metric.confusion.true_negative,
                "falseNegative": metric.confusion.false_negative,
            },
            "agreement": metric.agreement,
            "cohenKappa": metric.cohen_kappa,
            "spearman": metric.spearman,
            "suggestedThreshold": metric.suggested_threshold,
            "suggestedAgreement": metric.suggested_agreement,
        }
    )

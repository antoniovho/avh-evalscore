"""Translate annotations without changing their label or score semantics."""

from evalscore.domain.model.reliability.annotation import Annotation
from evalscore.infrastructure.adapters.output.reliability.persistence.dtos.annotation_dto import (
    AnnotationRecord,
)


def to_record(annotation: Annotation) -> AnnotationRecord:
    return AnnotationRecord(
        result_id=annotation.result_id,
        metric_id=annotation.metric_id,
        passed=annotation.passed,
        score=annotation.score,
        comment=annotation.comment,
        updated_at=annotation.updated_at,
    )


def from_record(record: AnnotationRecord) -> Annotation:
    return Annotation(
        result_id=record.result_id,
        metric_id=record.metric_id,
        passed=record.passed,
        score=record.score,
        comment=record.comment,
        updated_at=record.updated_at,
    )

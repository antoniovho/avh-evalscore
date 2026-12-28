"""One human annotation per immutable result metric."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)


class AnnotationRecord(Base):
    __tablename__ = "result_annotations"
    __table_args__ = (
        CheckConstraint(
            "passed IS NOT NULL OR score IS NOT NULL", name="ck_result_annotations_judgment"
        ),
        CheckConstraint(
            "score IS NULL OR score BETWEEN 0 AND 1", name="ck_result_annotations_score"
        ),
        {"schema": DATABASE_SCHEMA},
    )

    result_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluation_results.id", ondelete="CASCADE"),
        primary_key=True,
    )
    metric_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    score: Mapped[float | None] = mapped_column(Float)
    comment: Mapped[str | None] = mapped_column(String(4000))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

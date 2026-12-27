"""SQLAlchemy DTOs owned by the Comparisons persistence adapter."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)


class EvaluationBaselineRecord(Base):
    """Stored baseline run of an evaluation."""

    __tablename__ = "evaluation_baselines"
    __table_args__ = ({"schema": DATABASE_SCHEMA},)

    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    run_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluation_runs.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GatePolicyRecord(Base):
    """Stored quality gate of an evaluation."""

    __tablename__ = "evaluation_gate_policies"
    __table_args__ = (
        CheckConstraint(
            "min_pass_rate IS NULL OR min_pass_rate BETWEEN 0 AND 1",
            name="ck_evaluation_gate_policies_min_pass_rate",
        ),
        CheckConstraint(
            "max_score_drop IS NULL OR max_score_drop BETWEEN 0 AND 1",
            name="ck_evaluation_gate_policies_max_score_drop",
        ),
        CheckConstraint(
            "max_cost_increase IS NULL OR max_cost_increase BETWEEN 0 AND 100",
            name="ck_evaluation_gate_policies_max_cost_increase",
        ),
        CheckConstraint(
            "error_policy IN ('FAIL', 'EXCLUDE')",
            name="ck_evaluation_gate_policies_error_policy",
        ),
        {"schema": DATABASE_SCHEMA},
    )

    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    min_pass_rate: Mapped[float | None] = mapped_column(Float)
    max_score_drop: Mapped[float | None] = mapped_column(Float)
    max_cost_increase: Mapped[float | None] = mapped_column(Float)
    required_metrics: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    error_policy: Mapped[str] = mapped_column(String(16), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

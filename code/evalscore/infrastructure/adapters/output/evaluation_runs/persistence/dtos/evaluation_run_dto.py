"""SQLAlchemy DTOs owned by the Evaluation Runs persistence adapter."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)

# Keep in sync with the migrations; tests/integration/test_migrations.py detects drift.
RESULT_STATUS_CONSISTENCY = (
    "(status = 'ERROR' AND score IS NULL AND passed IS NULL AND reasoning IS NULL"
    " AND error_code IS NOT NULL AND error_message IS NOT NULL)"
    " OR (status IN ('PASSED', 'FAILED') AND score IS NOT NULL AND reasoning IS NOT NULL"
    " AND passed IS NOT NULL AND passed = (status = 'PASSED')"
    " AND error_code IS NULL AND error_message IS NULL)"
)


class EvaluationRunRecord(Base):
    """Stored durable evaluation run and its immutable configuration snapshot."""

    __tablename__ = "evaluation_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('CREATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="ck_evaluation_runs_status",
        ),
        Index("idx_evaluation_runs_status_created_at", "status", "created_at"),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    snapshot: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvaluationResultRecord(Base):
    """Stored immutable score for one case attempt."""

    __tablename__ = "evaluation_results"
    __table_args__ = (
        CheckConstraint("attempt >= 1", name="ck_evaluation_results_attempt"),
        CheckConstraint("score BETWEEN 0 AND 1", name="ck_evaluation_results_score"),
        CheckConstraint(
            "status IN ('PASSED', 'FAILED', 'ERROR')", name="ck_evaluation_results_status"
        ),
        CheckConstraint(RESULT_STATUS_CONSISTENCY, name="ck_evaluation_results_status_consistency"),
        UniqueConstraint(
            "run_id",
            "case_id",
            "attempt",
            name="uq_evaluation_results_run_case_attempt",
        ),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    run_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluation_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    case_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluation_cases.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    output: Mapped[str | None] = mapped_column(Text)
    output_truncated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    reasoning: Mapped[str | None] = mapped_column(Text)
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    trace: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    metric_scores: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    trajectory_check: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

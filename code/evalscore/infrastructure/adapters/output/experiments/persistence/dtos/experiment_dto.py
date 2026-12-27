"""SQLAlchemy DTOs owned by the Experiments persistence adapter."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)


class ExperimentRecord(Base):
    """Stored experiment definition and arena state."""

    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint("repetitions BETWEEN 1 AND 10", name="ck_experiments_repetitions"),
        CheckConstraint(
            "arena_status IN ('NOT_REQUESTED', 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED')",
            name="ck_experiments_arena_status",
        ),
        Index("idx_experiments_arena_status_created_at", "arena_status", "created_at"),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    baseline_variant: Mapped[str] = mapped_column(String(100), nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False)
    arena_criteria: Mapped[str | None] = mapped_column(Text)
    arena_status: Mapped[str] = mapped_column(String(32), nullable=False)
    arena_error: Mapped[str | None] = mapped_column(Text)
    arena_matches: Mapped[list[dict[str, object]]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ExperimentVariantRecord(Base):
    """Stored variant target of an experiment and the run evaluating it."""

    __tablename__ = "experiment_variants"
    __table_args__ = (
        UniqueConstraint("experiment_id", "name", name="uq_experiment_variants_name"),
        UniqueConstraint("run_id", name="uq_experiment_variants_run_id"),
        CheckConstraint("position >= 0", name="ck_experiment_variants_position"),
        {"schema": DATABASE_SCHEMA},
    )

    experiment_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.experiments.id", ondelete="CASCADE"),
        primary_key=True,
    )
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    target: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    run_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluation_runs.id", ondelete="RESTRICT"),
        nullable=False,
    )

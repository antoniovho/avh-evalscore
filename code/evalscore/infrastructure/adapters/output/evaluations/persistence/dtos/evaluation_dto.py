"""SQLAlchemy DTOs owned by the Evaluations persistence adapter."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)


class EvaluationRecord(Base):
    """Stored evaluation aggregate configuration."""

    __tablename__ = "evaluations"
    __table_args__ = (
        CheckConstraint("repetitions BETWEEN 1 AND 100", name="ck_evaluations_repetitions"),
        CheckConstraint("concurrency BETWEEN 1 AND 20", name="ck_evaluations_concurrency"),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    target: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    scorecard: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, nullable=False)
    concurrency: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvaluationCaseRecord(Base):
    """Stored evaluation case owned by one evaluation."""

    __tablename__ = "evaluation_cases"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('SINGLE_TURN', 'MULTI_TURN', 'TRAJECTORY')",
            name="ck_evaluation_cases_kind",
        ),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    evaluation_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.evaluations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    input: Mapped[str | None] = mapped_column(Text)
    messages: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'[]'::jsonb"),
    )
    expected_output: Mapped[str | None] = mapped_column(Text)
    trajectory: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    variables: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    context: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    retrieval_context: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    expected_tools: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    tags: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

"""SQLAlchemy DTOs owned by the Prompts persistence adapter."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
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

PROMPT_NAME_CONSTRAINT = "uq_prompts_name"


class PromptRecord(Base):
    """Stored prompt metadata."""

    __tablename__ = "prompts"
    __table_args__ = (
        UniqueConstraint("name", name=PROMPT_NAME_CONSTRAINT),
        CheckConstraint("latest_version >= 1", name="ck_prompts_latest_version"),
        {"schema": DATABASE_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    latest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PromptVersionRecord(Base):
    """Stored immutable content of one prompt version."""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_prompt_versions_version"),
        CheckConstraint(
            "origin IN ('MANUAL', 'OPTIMIZER', 'IMPORTED')", name="ck_prompt_versions_origin"
        ),
        {"schema": DATABASE_SCHEMA},
    )

    prompt_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(f"{DATABASE_SCHEMA}.prompts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    messages: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    origin: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    author: Mapped[str | None] = mapped_column(String(255))
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

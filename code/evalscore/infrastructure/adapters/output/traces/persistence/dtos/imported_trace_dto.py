from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.base import (
    DATABASE_SCHEMA,
    Base,
)


class ImportedTraceRecord(Base):
    __tablename__ = "imported_traces"
    __table_args__ = {"schema": DATABASE_SCHEMA}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(String(255), index=True)
    output: Mapped[str] = mapped_column(Text, nullable=False)
    trace: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

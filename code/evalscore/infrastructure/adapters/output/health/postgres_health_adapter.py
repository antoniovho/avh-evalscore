import asyncio
import logging

from sqlalchemy import text

from evalscore.application.ports.output.health.database_health_port import DatabaseHealthPort
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 2.0


class PostgresHealthAdapter(DatabaseHealthPort):
    """Run a bounded ``SELECT 1`` against PostgreSQL."""

    def __init__(self, session_provider: PostgresSessionProvider) -> None:
        self._session_provider = session_provider

    async def is_up(self) -> bool:
        try:
            async with (
                asyncio.timeout(_TIMEOUT_SECONDS),
                self._session_provider.session() as session,
            ):
                await session.execute(text("SELECT 1"))
        except Exception:
            logger.warning("database readiness check failed", exc_info=True)
            return False
        return True

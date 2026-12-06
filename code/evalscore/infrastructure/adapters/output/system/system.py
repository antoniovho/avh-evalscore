"""System adapters for time and identifier generation."""

from datetime import UTC, datetime
from uuid import UUID, uuid4


class SystemClock:
    """Return the current UTC time at the infrastructure boundary."""

    def now(self) -> datetime:
        """Return a timezone-aware UTC timestamp."""
        return datetime.now(UTC)


class UUID4IdentifierGenerator:
    """Generate random UUIDv4 identifiers for externally exposed resources."""

    def new(self) -> UUID:
        """Return a cryptographically random UUIDv4."""
        return uuid4()

from typing import Protocol


class DatabaseHealthPort(Protocol):
    """Checks that the database accepts queries."""

    async def is_up(self) -> bool:
        """Return whether a trivial query succeeds."""
        ...

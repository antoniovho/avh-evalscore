from datetime import datetime
from typing import Protocol


class ClockPort(Protocol):
    """Provides the current time without coupling domain behavior to a system clock."""

    def now(self) -> datetime:
        """Return the current UTC time."""
        ...

from typing import Protocol
from uuid import UUID


class IdentifierGeneratorPort(Protocol):
    """Generates stable identifiers without coupling use cases to a UUID implementation."""

    def new(self) -> UUID:
        """Return a new identifier."""
        ...

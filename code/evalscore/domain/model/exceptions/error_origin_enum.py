"""Origin classification for Evalscore domain failures."""

from enum import StrEnum


class ErrorOrigin(StrEnum):
    """Source of a failure, independent of transport status codes."""

    USER = "USER"
    INTERNAL = "INTERNAL"
    PROVIDER = "PROVIDER"

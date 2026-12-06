from enum import Enum

from evalscore.application.queries.pagination import SortOrder


def enum_value(value: object) -> str:
    """Read a generated string enum while accepting a plain string in tests."""
    return value.value if isinstance(value, Enum) else str(value)


def sort_order(value: str | Enum | None) -> SortOrder:
    return SortOrder(enum_value(value or SortOrder.DESC))

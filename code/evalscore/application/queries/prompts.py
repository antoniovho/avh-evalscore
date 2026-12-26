from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from evalscore.application.queries.pagination import SortOrder
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion


class PromptSortBy(StrEnum):
    """Whitelisted ordering fields for prompts."""

    NAME = "NAME"
    CREATED_AT = "CREATED_AT"
    UPDATED_AT = "UPDATED_AT"


@dataclass(frozen=True)
class ListPromptsQuery:
    """Selection and paging criteria for prompts."""

    offset: int
    limit: int
    sort_by: PromptSortBy = PromptSortBy.UPDATED_AT
    order: SortOrder = SortOrder.DESC
    name: str | None = None


@dataclass(frozen=True)
class ListPromptVersionsQuery:
    """Paging criteria for the versions of one prompt, ordered by version number."""

    prompt_id: UUID
    offset: int
    limit: int
    order: SortOrder = SortOrder.DESC


@dataclass(frozen=True)
class PromptPage:
    """A stable, offset-based page of prompts."""

    data: tuple[Prompt, ...]
    offset: int
    limit: int
    total: int


@dataclass(frozen=True)
class PromptVersionPage:
    """A stable, offset-based page of prompt versions."""

    data: tuple[PromptVersion, ...]
    offset: int
    limit: int
    total: int

"""Map optimization persistence while publishing candidate prompt versions atomically."""

from datetime import datetime
from uuid import UUID

from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.queries.optimizations import (
    ListPromptOptimizationsQuery,
    PromptOptimizationPage,
)
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.optimizations.prompt_optimization import (
    OptimizationStatus,
    PromptOptimization,
)
from evalscore.domain.model.prompts.prompt import Prompt, PromptVersion, PromptVersionOrigin
from evalscore.domain.model.prompts.prompt_template import PromptMessage
from evalscore.infrastructure.adapters.output.optimizations.persistence.mappers.prompt_optimization_persistence_mapper import (  # noqa: E501
    job_from_record,
    job_to_record,
)
from evalscore.infrastructure.adapters.output.optimizations.persistence.repositories.prompt_optimization_repository import (  # noqa: E501
    PromptOptimizationRepository,
)
from evalscore.infrastructure.adapters.output.prompts.persistence.mappers.prompt_persistence_mapper import (  # noqa: E501
    prompt_to_record,
    version_to_record,
)


class PromptOptimizationPersistenceAdapter(PromptOptimizationRepositoryPort):
    def __init__(self, repository: PromptOptimizationRepository) -> None:
        self._repository = repository

    async def create(self, job: PromptOptimization) -> PromptOptimization:
        return job_from_record(await self._repository.create(job_to_record(job)))

    async def find_by_id(self, identifier: UUID) -> PromptOptimization | None:
        record = await self._repository.find_by_id(identifier)
        return job_from_record(record) if record is not None else None

    async def find_page(self, query: ListPromptOptimizationsQuery) -> PromptOptimizationPage:
        records, total = await self._repository.find_page(query)
        return PromptOptimizationPage(
            tuple(job_from_record(r) for r in records), query.offset, query.limit, total
        )

    async def claim_next(self, now: datetime) -> PromptOptimization | None:
        record = await self._repository.claim_next(now)
        return job_from_record(record) if record is not None else None

    async def finish(
        self,
        job: PromptOptimization,
        claimed_at: datetime,
        candidates: tuple[tuple[PromptMessage, ...], ...] = (),
    ) -> PromptOptimization:
        prompt, versions = None, ()
        if job.status is OptimizationStatus.COMPLETED:
            if len(candidates) != len(job.candidate_versions) or not candidates:
                raise ValueError("completed optimization requires all candidate content")
            for messages in candidates:
                job.validate_candidate(messages)
            prompt = prompt_to_record(
                Prompt(
                    job.identifier,
                    f"optimizer-{job.identifier}",
                    f"Candidates from run {job.source_run.identifier}",
                    len(candidates),
                    job.updated_at,
                    job.updated_at,
                )
            )
            versions = tuple(
                version_to_record(
                    PromptVersion(
                        job.identifier,
                        number,
                        messages,
                        PromptVersionOrigin.OPTIMIZER,
                        job.updated_at,
                        notes=(
                            f"GEPA candidate from optimization {job.identifier}; "
                            "improvement not guaranteed"
                        ),
                    )
                )
                for number, messages in enumerate(candidates, 1)
            )
        record = await self._repository.finish(job_to_record(job), claimed_at, prompt, versions)
        if record is None:
            raise EntityNotFoundError("prompt optimization", str(job.identifier))
        return job_from_record(record)

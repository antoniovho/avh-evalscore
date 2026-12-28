"""Bound and fence background optimization work, publishing all candidates atomically."""

import asyncio
import logging

from evalscore.application.ports.input.optimizations.process_next_prompt_optimization_port import (
    ProcessNextPromptOptimizationPort,
)
from evalscore.application.ports.output.persistence.optimizations.prompt_optimization_repository_port import (  # noqa: E501
    PromptOptimizationRepositoryPort,
)
from evalscore.application.ports.output.providers.prompt_optimizer_port import PromptOptimizerPort
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.domain.model.optimizations.prompt_optimization import (
    OPTIMIZATION_TIMEOUT_SECONDS,
    PromptOptimization,
)

logger = logging.getLogger(__name__)


class ProcessNextPromptOptimizationUseCase(ProcessNextPromptOptimizationPort):
    def __init__(
        self,
        jobs: PromptOptimizationRepositoryPort,
        optimizer: PromptOptimizerPort,
        clock: ClockPort,
    ) -> None:
        self._jobs, self._optimizer, self._clock = jobs, optimizer, clock

    async def execute(self, value: None = None) -> PromptOptimization | None:
        job = await self._jobs.claim_next(self._clock.now())
        if job is None:
            return None
        claimed_at = job.updated_at
        candidates = ()
        try:
            async with asyncio.timeout(OPTIMIZATION_TIMEOUT_SECONDS):
                candidates = await self._optimizer.optimize(job)
                job.complete(candidates, self._clock.now())
        except asyncio.CancelledError:
            job.fail("optimization worker stopped before completion", self._clock.now())
            await asyncio.shield(self._jobs.finish(job, claimed_at))
            raise
        except TimeoutError:
            job.fail("optimization exceeded its execution deadline", self._clock.now())
            candidates = ()
        except Exception as error:
            # Provider errors can contain credentials or prompt content: store/log only the type.
            logger.warning("Optimization %s failed (%s)", job.identifier, type(error).__name__)
            job.fail("optimization provider or candidate validation failed", self._clock.now())
            candidates = ()
        return await self._jobs.finish(job, claimed_at, candidates)

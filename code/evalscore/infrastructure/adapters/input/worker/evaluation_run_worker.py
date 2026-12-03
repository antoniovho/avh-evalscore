"""Worker orchestration for durable evaluation runs."""

import asyncio
import logging

from evalscore.application.ports.input.evaluation_runs.process_next_evaluation_run_port import (
    ProcessNextEvaluationRunPort,
)

logger = logging.getLogger(__name__)


class EvaluationRunWorker:
    """Continuously process queued runs while keeping HTTP request handling independent."""

    def __init__(self, processor: ProcessNextEvaluationRunPort, idle_poll_seconds: float) -> None:
        self._processor = processor
        self._idle_poll_seconds = idle_poll_seconds
        self._stop_event = asyncio.Event()

    async def run(self) -> None:
        """Process runs until a graceful shutdown is requested."""
        while not self._stop_event.is_set():
            try:
                evaluation_run = await self._processor.execute()
            except Exception:
                logger.exception("evaluation worker failed while processing a run")
                evaluation_run = None
            if evaluation_run is None:
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self._idle_poll_seconds)
                except TimeoutError:
                    continue

    def stop(self) -> None:
        """Request a graceful stop after the current processing cycle."""
        self._stop_event.set()

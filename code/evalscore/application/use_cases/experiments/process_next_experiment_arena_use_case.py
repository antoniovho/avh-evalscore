import asyncio
import logging
from collections.abc import Mapping, Sequence
from uuid import UUID

from evalscore.application.ports.input.experiments.process_next_experiment_arena_port import (
    ProcessNextExperimentArenaPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.experiments import (
    experiment_repository_port,
)
from evalscore.application.ports.output.providers.arena_judge_port import ArenaJudgePort
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.domain.model.evaluation_runs.evaluation_result import (
    EvaluationResult,
    EvaluationResultStatus,
)
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRun, EvaluationRunStatus
from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.experiments.arena_execution import ARENA_TIMEOUT_SECONDS
from evalscore.domain.model.experiments.experiment import ArenaMatch, Experiment

logger = logging.getLogger(__name__)


class _ArenaAbortedError(Exception):
    """The arena cannot be judged; the message is safe to store on the experiment."""


class ProcessNextExperimentArenaUseCase(ProcessNextExperimentArenaPort):
    """Ask the evaluation judge to pick the best variant output for every case."""

    def __init__(
        self,
        experiment_repository: experiment_repository_port.ExperimentRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        arena_judge: ArenaJudgePort,
        clock: ClockPort,
    ) -> None:
        self._experiment_repository = experiment_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._arena_judge = arena_judge
        self._clock = clock

    async def execute(self, _: None = None) -> Experiment | None:
        """Judge the oldest pending arena whose runs finished, recording any failure."""
        experiment = await self._experiment_repository.claim_next_pending_arena(self._clock.now())
        if experiment is None:
            return None
        claimed_at = experiment.updated_at
        try:
            if any(
                variant.run_status is not EvaluationRunStatus.COMPLETED
                for variant in experiment.variants
            ):
                experiment.fail_arena("not every variant run completed", self._clock.now())
            else:
                async with asyncio.timeout(ARENA_TIMEOUT_SECONDS):
                    matches = await self._judge(experiment)
                experiment.complete_arena(matches, self._clock.now())
        except asyncio.CancelledError:
            experiment.fail_arena("arena worker stopped before completion", self._clock.now())
            await asyncio.shield(
                self._experiment_repository.save(experiment, claimed_at=claimed_at)
            )
            raise
        except TimeoutError:
            experiment.fail_arena(
                "arena judging exceeded its execution deadline", self._clock.now()
            )
        except (DomainException, _ArenaAbortedError) as error:
            experiment.fail_arena(str(error), self._clock.now())
        except Exception as error:
            logger.exception("Arena of experiment %s failed.", experiment.identifier)
            experiment.fail_arena(
                f"arena judging failed: {type(error).__name__}", self._clock.now()
            )
        return await self._experiment_repository.save(experiment, claimed_at=claimed_at)

    async def _judge(self, experiment: Experiment) -> tuple[ArenaMatch, ...]:
        runs: dict[str, EvaluationRun] = {}
        outputs: dict[str, Mapping[UUID, str]] = {}
        for variant in experiment.variants:
            run = await self._evaluation_run_repository.find_by_id(variant.run_id)
            if run is None:
                raise _ArenaAbortedError(f"the run of variant '{variant.name}' no longer exists")
            runs[variant.name] = run
            outputs[variant.name] = _first_outputs(
                await self._evaluation_run_repository.list_results(variant.run_id)
            )
        reference = runs[experiment.baseline_variant]
        judge = reference.snapshot.scorecard.judge
        criteria = experiment.arena_criteria
        if judge is None or criteria is None:
            raise _ArenaAbortedError("the arena requires a judge and criteria")
        matches: list[ArenaMatch] = []
        for evaluation_case in reference.case_snapshot:
            contestants = {
                name: case_outputs[evaluation_case.identifier]
                for name, case_outputs in outputs.items()
                if evaluation_case.identifier in case_outputs
            }
            if len(contestants) < 2:
                continue
            winner = await self._arena_judge.compare(judge, criteria, evaluation_case, contestants)
            matches.append(
                ArenaMatch(
                    case_id=evaluation_case.identifier,
                    contestants=tuple(contestants),
                    winner=winner,
                )
            )
        return tuple(matches)


def _first_outputs(results: Sequence[EvaluationResult]) -> dict[UUID, str]:
    """Return, per case, the output of the earliest attempt that did not error."""
    outputs: dict[UUID, str] = {}
    for result in sorted(results, key=lambda item: item.attempt):
        if (
            result.status is not EvaluationResultStatus.ERROR
            and result.output is not None
            and result.case_id not in outputs
        ):
            outputs[result.case_id] = result.output
    return outputs

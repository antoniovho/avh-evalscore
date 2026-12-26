import asyncio
from uuid import UUID

from evalscore.application.ports.input.experiments.get_experiment_leaderboard_port import (
    GetExperimentLeaderboardPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.experiments import (
    experiment_repository_port,
)
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluation_runs.evaluation_run import EvaluationRunStatus
from evalscore.domain.model.exceptions.entity_not_found_error import EntityNotFoundError
from evalscore.domain.model.exceptions.experiment_not_finished_error import (
    ExperimentNotFinishedError,
)
from evalscore.domain.model.experiments.experiment import ExperimentStatus
from evalscore.domain.model.experiments.leaderboard import Leaderboard, build_leaderboard


class GetExperimentLeaderboardUseCase(GetExperimentLeaderboardPort):
    """Rank the variants of a finished experiment from the results of their runs."""

    def __init__(
        self,
        experiment_repository: experiment_repository_port.ExperimentRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
    ) -> None:
        self._experiment_repository = experiment_repository
        self._evaluation_run_repository = evaluation_run_repository

    async def execute(self, experiment_id: UUID) -> Leaderboard:
        """Return the leaderboard, or raise while the experiment is still running."""
        experiment = await self._experiment_repository.find_by_id(experiment_id)
        if experiment is None:
            raise EntityNotFoundError("experiment", str(experiment_id))
        if experiment.status is ExperimentStatus.RUNNING:
            raise ExperimentNotFinishedError(str(experiment_id))
        completed = [
            variant
            for variant in experiment.variants
            if variant.run_status is EvaluationRunStatus.COMPLETED
        ]
        results: dict[str, list[EvaluationResult]] = {
            variant.name: await self._evaluation_run_repository.list_results(variant.run_id)
            for variant in completed
        }
        expected_tools: dict[UUID, tuple[str, ...]] = {}
        if completed:
            run = await self._evaluation_run_repository.find_by_id(completed[0].run_id)
            if run is not None:
                expected_tools = {
                    case.identifier: tuple(tool.name for tool in case.details.expected_tools)
                    for case in run.case_snapshot
                    if case.details.expected_tools
                }
        # Bootstrap resampling is CPU bound; keep it off the event loop.
        return await asyncio.to_thread(build_leaderboard, experiment, results, expected_tools)

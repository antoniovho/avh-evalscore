from evalscore.application.commands.comparisons import SetEvaluationBaselineCommand
from evalscore.application.ports.input.comparisons.set_evaluation_baseline_port import (
    SetEvaluationBaselinePort,
)
from evalscore.application.ports.output.persistence.comparisons.evaluation_baseline_repository_port import (  # noqa: E501
    EvaluationBaselineRepositoryPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs import (
    evaluation_run_repository_port as run_repository_port,
)
from evalscore.application.ports.output.persistence.evaluations.evaluation_repository_port import (
    EvaluationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.comparisons.lookups import (
    require_completed,
    require_evaluation,
    require_run,
)
from evalscore.domain.model.comparisons.evaluation_baseline import EvaluationBaseline
from evalscore.domain.model.exceptions.validation_error import ValidationError


class SetEvaluationBaselineUseCase(SetEvaluationBaselinePort):
    """Select a COMPLETED run of the evaluation as its baseline."""

    def __init__(
        self,
        evaluation_repository: EvaluationRepositoryPort,
        evaluation_run_repository: run_repository_port.EvaluationRunRepositoryPort,
        baseline_repository: EvaluationBaselineRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self._evaluation_repository = evaluation_repository
        self._evaluation_run_repository = evaluation_run_repository
        self._baseline_repository = baseline_repository
        self._clock = clock

    async def execute(self, command: SetEvaluationBaselineCommand) -> EvaluationBaseline:
        """Store the baseline after checking the run exists, belongs here and completed."""
        await require_evaluation(self._evaluation_repository, command.evaluation_id)
        run = await require_run(self._evaluation_run_repository, command.run_id)
        if run.evaluation_id != command.evaluation_id:
            raise ValidationError(
                f"evaluation run '{run.identifier}' belongs to another evaluation"
            )
        require_completed(run)
        return await self._baseline_repository.save(
            EvaluationBaseline(
                evaluation_id=command.evaluation_id,
                run_id=run.identifier,
                updated_at=self._clock.now(),
            )
        )

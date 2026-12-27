from evalscore.application.commands.reliability import SetResultAnnotationCommand
from evalscore.application.ports.input.reliability.set_result_annotation_port import (
    SetResultAnnotationPort,
)
from evalscore.application.ports.output.persistence.evaluation_runs.evaluation_run_repository_port import (  # noqa: E501
    EvaluationRunRepositoryPort,
)
from evalscore.application.ports.output.persistence.reliability.annotation_repository_port import (
    AnnotationRepositoryPort,
)
from evalscore.application.ports.output.system.clock_port import ClockPort
from evalscore.application.use_cases.reliability.lookups import require_metric
from evalscore.domain.model.reliability.annotation import Annotation


class SetResultAnnotationUseCase(SetResultAnnotationPort):
    """SetResultAnnotation against immutable run evidence."""

    def __init__(
        self,
        evaluation_run_repository: EvaluationRunRepositoryPort,
        annotation_repository: AnnotationRepositoryPort,
        clock: ClockPort,
    ) -> None:
        self._runs = evaluation_run_repository
        self._annotations = annotation_repository
        self._clock = clock

    async def execute(self, command: SetResultAnnotationCommand) -> Annotation:
        await require_metric(self._runs, command.run_id, command.result_id, command.metric_id)
        annotation = Annotation(
            command.result_id,
            command.metric_id,
            self._clock.now(),
            command.passed,
            command.score,
            command.comment,
        )
        return await self._annotations.save(annotation)

from typing import Protocol

from evalscore.application.commands.reliability import SetResultAnnotationCommand
from evalscore.domain.model.reliability.annotation import Annotation


class SetResultAnnotationPort(Protocol):
    """SetResultAnnotation application boundary."""

    async def execute(self, command: SetResultAnnotationCommand) -> Annotation: ...

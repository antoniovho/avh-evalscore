"""Failure caused by reading the outcome of an experiment that is still running."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class ExperimentNotFinishedError(DomainException):
    """Raised when a leaderboard is requested before the experiment finishes."""

    def __init__(self, experiment_id: str) -> None:
        super().__init__(
            error=DomainError.EXPERIMENT_NOT_FINISHED,
            origin=ErrorOrigin.USER,
            error_description=f"experiment '{experiment_id}' is still running",
        )

"""Failure caused by judged metrics in a scorecard without a judge."""

from evalscore.domain.model.exceptions.domain_exception import DomainException
from evalscore.domain.model.exceptions.error_codes_enum import DomainError
from evalscore.domain.model.exceptions.error_origin_enum import ErrorOrigin


class JudgeRequiredError(DomainException):
    """Raised when a scorecard has no judge but some of its metrics require one."""

    def __init__(self, metric_ids: tuple[str, ...]) -> None:
        super().__init__(
            error=DomainError.JUDGE_REQUIRED,
            origin=ErrorOrigin.USER,
            error_description="a judge is required by scorecard metrics: " + ", ".join(metric_ids),
        )
        self.metric_ids = metric_ids

"""Judge verdicts on the individual decisions an agent took during one attempt."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from evalscore.domain.model.exceptions.invalid_evaluation_result_error import (
    InvalidEvaluationResultError,
)
from evalscore.domain.model.traces.evaluation_trace import bound_text

MAX_DECISION_AUDIT_ENTRIES = 1000
MAX_AUDIT_STEP_ID_LENGTH = 100
MAX_AUDIT_AVAILABLE_TOOLS = 50
MAX_AUDIT_TOOL_NAME_LENGTH = 255
MAX_AUDIT_TEXT_LENGTH = 5000


class DecisionVerdict(StrEnum):
    """Judge verdict on one agent decision."""

    OPTIMAL = "OPTIMAL"
    ACCEPTABLE = "ACCEPTABLE"
    SUBOPTIMAL = "SUBOPTIMAL"
    WRONG = "WRONG"

    @property
    def weight(self) -> float:
        """Return the verdict's contribution to the decision quality score."""
        return _VERDICT_WEIGHTS[self]


_VERDICT_WEIGHTS = {
    DecisionVerdict.OPTIMAL: 1.0,
    DecisionVerdict.ACCEPTABLE: 0.7,
    DecisionVerdict.SUBOPTIMAL: 0.3,
    DecisionVerdict.WRONG: 0.0,
}


@dataclass(frozen=True)
class DecisionAuditEntry:
    """Judge assessment of one MODEL step that requested tools or gave the final answer."""

    step_id: str
    available_tools: tuple[str, ...]
    chosen_action: str
    verdict: DecisionVerdict
    reason: str
    better_alternative: str | None = None

    def __post_init__(self) -> None:
        if not 1 <= len(self.step_id) <= MAX_AUDIT_STEP_ID_LENGTH:
            raise InvalidEvaluationResultError(
                f"a decision audit step id requires between 1 and {MAX_AUDIT_STEP_ID_LENGTH} "
                "characters"
            )
        if len(self.available_tools) > MAX_AUDIT_AVAILABLE_TOOLS or any(
            len(tool) > MAX_AUDIT_TOOL_NAME_LENGTH for tool in self.available_tools
        ):
            raise InvalidEvaluationResultError(
                f"a decision audit lists at most {MAX_AUDIT_AVAILABLE_TOOLS} tools of up to "
                f"{MAX_AUDIT_TOOL_NAME_LENGTH} characters"
            )
        texts = (self.chosen_action, self.reason, self.better_alternative or "")
        if any(len(text) > MAX_AUDIT_TEXT_LENGTH for text in texts):
            raise InvalidEvaluationResultError(
                f"decision audit texts are limited to {MAX_AUDIT_TEXT_LENGTH} characters"
            )

    @classmethod
    def bounded(
        cls,
        *,
        step_id: str,
        available_tools: Iterable[str],
        chosen_action: str,
        verdict: DecisionVerdict,
        reason: str,
        better_alternative: str | None = None,
    ) -> "DecisionAuditEntry":
        """Build an entry from judge output, cutting every value to the audit limits."""
        return cls(
            step_id=_bounded(step_id, MAX_AUDIT_STEP_ID_LENGTH),
            available_tools=tuple(
                _bounded(tool, MAX_AUDIT_TOOL_NAME_LENGTH)
                for tool in list(available_tools)[:MAX_AUDIT_AVAILABLE_TOOLS]
            ),
            chosen_action=_bounded(chosen_action, MAX_AUDIT_TEXT_LENGTH),
            verdict=verdict,
            reason=_bounded(reason, MAX_AUDIT_TEXT_LENGTH),
            better_alternative=(
                _bounded(better_alternative, MAX_AUDIT_TEXT_LENGTH)
                if better_alternative is not None
                else None
            ),
        )


def _bounded(value: str, max_chars: int) -> str:
    return bound_text(value, max_chars)[0] or ""

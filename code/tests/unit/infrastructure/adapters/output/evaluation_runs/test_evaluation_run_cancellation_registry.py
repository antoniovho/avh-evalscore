from uuid import uuid4

from evalscore.infrastructure.adapters.output.evaluation_runs.cancellation.evaluation_run_cancellation_registry import (  # noqa: E501
    EvaluationRunCancellationRegistry,
)


class TestEvaluationRunCancellationRegistry:
    def test_when_active_run_is_cancelled_expect_its_signal_set(self) -> None:
        registry = EvaluationRunCancellationRegistry()
        run_id = uuid4()

        signal = registry.register(run_id)
        registry.request_cancellation(run_id)

        assert signal.is_set()

    def test_when_run_is_unregistered_expect_later_cancellation_ignored(self) -> None:
        registry = EvaluationRunCancellationRegistry()
        run_id = uuid4()
        signal = registry.register(run_id)

        registry.unregister(run_id)
        registry.request_cancellation(run_id)

        assert not signal.is_set()

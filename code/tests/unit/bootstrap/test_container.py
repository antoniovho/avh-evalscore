import pytest

from evalscore.application.ports.input.evaluations.create_evaluation_port import (
    CreateEvaluationPort,
)
from evalscore.application.use_cases.evaluations.create_evaluation_use_case import (
    CreateEvaluationUseCase,
)
from evalscore.bootstrap import container
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)


class TestContainer:
    async def test_when_requested_twice_expect_shared_configured_injector(
        self, configured_environment: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(container, "_injector", None)

        injector = container.get_injector()
        try:
            assert container.get_injector() is injector
            assert isinstance(injector.inject(CreateEvaluationPort), CreateEvaluationUseCase)
        finally:
            await injector.inject(PostgresDatabaseConfiguration).dispose()

from pytest_mock import MockerFixture
from sqlalchemy.ext.asyncio import AsyncSession

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)


class TestPostgresSessionProvider:
    async def test_when_session_is_requested_expect_a_factory_session_closed_after_use(
        self, mocker: MockerFixture
    ) -> None:
        database = mocker.Mock(spec=PostgresDatabaseConfiguration)
        session = mocker.MagicMock(spec=AsyncSession)
        session.__aenter__.return_value = session
        database.session_factory.return_value = session
        provider = PostgresSessionProvider(database)

        async with provider.session() as opened_session:
            assert opened_session is session

        database.session_factory.assert_called_once_with()
        session.__aexit__.assert_awaited_once()

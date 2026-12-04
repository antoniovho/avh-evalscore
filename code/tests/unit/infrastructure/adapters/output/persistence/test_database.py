import pytest
from pytest_mock import MockerFixture
from sqlalchemy.ext.asyncio import AsyncEngine

from evalscore.config import PostgresDatabaseSettings
from evalscore.infrastructure.adapters.output.commons.persistence.postgres import (
    postgres_database_configuration as database,
)


class TestPostgresDatabaseConfiguration:
    async def test_when_configured_expect_non_expiring_sessions_and_engine_cleanup(
        self, mocker: MockerFixture
    ) -> None:
        settings = PostgresDatabaseSettings(
            _env_file=None, host="localhost", name="evalscore_test", user="postgres", password=""
        )
        engine = mocker.Mock(spec=AsyncEngine)
        create_engine = mocker.patch.object(database, "create_async_engine", return_value=engine)
        configuration = database.PostgresDatabaseConfiguration(settings)

        await configuration.dispose()

        create_engine.assert_called_once_with(settings.connection_url, pool_size=5, max_overflow=10)
        assert configuration.session_factory.kw["bind"] is engine
        assert configuration.session_factory.kw["expire_on_commit"] is False
        engine.dispose.assert_awaited_once()

    def test_when_engine_creation_fails_expect_error_propagated(
        self, mocker: MockerFixture
    ) -> None:
        settings = PostgresDatabaseSettings(
            _env_file=None, host="localhost", name="evalscore_test", user="postgres", password=""
        )
        mocker.patch.object(database, "create_async_engine", side_effect=ValueError("invalid URL"))

        with pytest.raises(ValueError, match="invalid URL"):
            database.PostgresDatabaseConfiguration(settings)

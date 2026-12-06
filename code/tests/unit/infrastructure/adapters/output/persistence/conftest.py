import pytest
from pytest_mock import MockerFixture
from sqlalchemy.engine import Result
from sqlalchemy.ext.asyncio import AsyncSession

from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)


@pytest.fixture
def session(mocker: MockerFixture):
    session = mocker.MagicMock(spec=AsyncSession)
    session.__aenter__.return_value = session
    session.get.return_value = None
    session.execute.return_value = mocker.Mock(spec=Result)
    return session


@pytest.fixture
def database(mocker: MockerFixture, session) -> PostgresSessionProvider:
    database = mocker.Mock(spec=PostgresSessionProvider)
    database.session.return_value = session
    return database

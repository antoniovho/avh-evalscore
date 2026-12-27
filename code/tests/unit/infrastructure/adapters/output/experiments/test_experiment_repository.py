from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock

import pytest

from evalscore.infrastructure.adapters.output.experiments.persistence.mappers.experiment_persistence_mapper import (  # noqa: E501
    experiment_to_record,
    variants_to_records,
)
from evalscore.infrastructure.adapters.output.experiments.persistence.repositories import (
    experiment_repository as module,
)
from tests.mothers.evaluations import NOW
from tests.mothers.experiments import EXPERIMENT_ID, an_experiment


class _Session:
    def __init__(self, *, record=None, scalar=None):
        self.record = record
        self.scalar_value = scalar
        self.added = []

    async def get(self, *_args, **_kwargs):
        return self.record

    async def scalar(self, _statement):
        return self.scalar_value

    async def flush(self):
        return None

    def add_all(self, values):
        self.added.extend(values)

    def add(self, value):
        self.added.append(value)

    def begin(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None


class _Provider:
    def __init__(self, session):
        self._session = session

    @asynccontextmanager
    async def session(self):
        yield self._session


@pytest.fixture
def records():
    experiment = an_experiment()
    return experiment_to_record(experiment), variants_to_records(experiment)


async def test_repository_returns_none_for_missing_experiment(records):
    repository = module.ExperimentRepository(_Provider(_Session()))
    assert await repository.find_by_id(EXPERIMENT_ID) is None


async def test_repository_save_arena_returns_none_for_missing_experiment(records):
    repository = module.ExperimentRepository(_Provider(_Session()))
    assert await repository.save_arena(records[0]) is None


async def test_repository_create_returns_stored_experiment(records):
    record, variants = records
    runs = [Mock(id=variant.run_id, status="COMPLETED") for variant in variants]
    repository = module.ExperimentRepository(_Provider(_Session()))
    stored = await repository.create(record, variants, runs)
    assert stored.record is record
    assert [item.run_status for item in stored.variants] == ["COMPLETED", "COMPLETED"]


async def test_repository_find_page_returns_empty_page(monkeypatch, records):
    monkeypatch.setattr(module, "read_page", AsyncMock(return_value=([], 0)))
    repository = module.ExperimentRepository(_Provider(_Session()))
    query = Mock(
        sort_by=module.ExperimentSortBy.NAME,
        order=module.SortOrder.ASC,
        evaluation_id=None,
        offset=0,
        limit=20,
    )
    assert await repository.find_page(query) == ([], 0)


async def test_repository_claim_returns_none_when_no_arena_is_available():
    repository = module.ExperimentRepository(_Provider(_Session(scalar=None)))
    assert await repository.claim_next_pending_arena(NOW) is None

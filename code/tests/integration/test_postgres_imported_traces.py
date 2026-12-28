import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest

from evalscore.application.queries.traces import ListImportedTracesQuery
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_session_provider import (  # noqa: E501
    PostgresSessionProvider,
)
from evalscore.infrastructure.adapters.output.traces.persistence.imported_trace_persistence_adapter import (  # noqa: E501
    ImportedTracePersistenceAdapter,
)
from evalscore.infrastructure.adapters.output.traces.persistence.repositories.imported_trace_repository import (  # noqa: E501
    ImportedTraceRepository,
)
from tests.mothers.imported_traces import an_imported_trace

pytestmark = pytest.mark.integration


async def test_trace_retry_concurrency_and_filters(integration_database):
    store = ImportedTracePersistenceAdapter(
        ImportedTraceRepository(PostgresSessionProvider(integration_database))
    )
    trace = an_imported_trace()
    assert await store.find_by_id(trace.identifier) is None
    results = await asyncio.gather(store.create_many((trace,)), store.create_many((trace,)))
    assert results == [(trace,), (trace,)]
    assert await store.find_by_id(trace.identifier) == trace
    later = replace(
        trace,
        identifier=uuid4(),
        trace_id="other",
        created_at=trace.created_at + timedelta(seconds=1),
    )
    await store.create_many((later,))
    page = await store.find_page(ListImportedTracesQuery(limit=1))
    assert page.total == 2 and page.data == (later,)
    assert (await store.find_page(ListImportedTracesQuery(offset=1))).data == (trace,)
    assert (await store.find_page(ListImportedTracesQuery(trace_id=trace.trace_id))).total == 1
    assert (await store.find_page(ListImportedTracesQuery(session_id="absent"))).total == 0

import asyncio
import json
import re
from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
import pytest_asyncio
import yaml
from openapi_schema_validator import OAS30Validator, oas30_format_checker
from opyoid import Injector, Module
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT4
from sqlalchemy.ext.asyncio import AsyncEngine

from evalscore.application.ports.output.providers.arena_judge_port import ArenaJudgePort
from evalscore.application.ports.output.providers.evaluation_availability_port import (
    EvaluationAvailabilityPort,
)
from evalscore.application.ports.output.providers.evaluation_engine_port import EvaluationEnginePort
from evalscore.application.ports.output.providers.profile_catalog_port import ProfileCatalogPort
from evalscore.application.ports.output.providers.prompt_optimizer_port import PromptOptimizerPort
from evalscore.application.ports.output.providers.remote_prompt_registry_port import (
    RemotePromptRegistryPort,
)
from evalscore.application.ports.output.providers.target_invoker_port import TargetInvokerPort
from evalscore.application.ports.output.providers.target_invoker_resolver_port import (
    TargetInvokerResolverPort,
)
from evalscore.application.services.availability import EvaluationAvailability
from evalscore.bootstrap import container
from evalscore.config import ProviderProfilesSettings
from evalscore.domain.domain_module import DomainModule
from evalscore.domain.model.evaluation_runs.evaluation_result import EvaluationResult
from evalscore.domain.model.evaluations.evaluation import Evaluation
from evalscore.domain.model.evaluations.evaluation_case import EvaluationCase
from evalscore.domain.model.prompts.prompt_template import PromptMessage
from evalscore.domain.model.traces.evaluation_trace import TargetInvocationResult
from evalscore.infrastructure.adapters.input.http.security import (
    AuthenticatedPrincipal,
    JwtAuthenticator,
)
from evalscore.infrastructure.adapters.output.commons.persistence.postgres.postgres_database_configuration import (  # noqa: E501
    PostgresDatabaseConfiguration,
)
from evalscore.infrastructure.adapters.output.providers.catalog.profile_catalog_adapter import (
    ProviderProfileCatalogAdapter,
)
from evalscore.infrastructure.infrastructure_module import DatabaseModule, SystemModule
from evalscore.main import create_application
from tests.mothers.evaluations import a_result, a_trace
from tests.mothers.experiments import StubArenaJudge
from tests.mothers.imported_traces import a_logging_event
from tests.mothers.prompts import StubRemotePromptRegistry

pytestmark = pytest.mark.integration


async def test_import_and_trace_run_reuses_evidence_without_invoking_target(http_client):
    client, target = http_client
    imported = await client.post("/v1/traces", json=[a_logging_event()])
    assert imported.status_code == 200, imported.text
    trace = imported.json()["data"][0]
    retried = await client.post("/v1/traces", json=[a_logging_event()])
    assert retried.json() == imported.json()
    assert (await client.get(f"/v1/traces/{trace['id']}")).json() == trace
    page = await client.get("/v1/traces", params={"sessionId": "session-1"})
    assert page.json()["pagination"]["total"] == 1
    evaluation_id = await _create_evaluation(client)
    case = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={
            "kind": "SINGLE_TURN",
            "name": "Imported case",
            "input": "hello",
            "expectedOutput": "hello",
        },
    )
    assert case.status_code == 201, case.text
    body = {"bindings": [{"caseId": case.json()["id"], "traceId": trace["id"]}]}
    scheduled = await client.post(f"/v1/evaluations/{evaluation_id}/trace-runs", json=body)
    assert scheduled.status_code == 202, scheduled.text
    run = await _wait_for_status(client, scheduled.json()["id"], "COMPLETED")
    assert scheduled.headers["location"].endswith(run["id"])
    results = (await client.get(f"/v1/evaluation-runs/{run['id']}/results")).json()["data"]
    assert len(results) == 1 and results[0]["output"] == "hello"
    assert target.prompts == []
    assert (
        await client.post(
            f"/v1/evaluations/{evaluation_id}/trace-runs", json={"bindings": body["bindings"] * 2}
        )
    ).status_code == 422
    body["bindings"][0]["traceId"] = str(uuid4())
    assert (
        await client.post(f"/v1/evaluations/{evaluation_id}/trace-runs", json=body)
    ).status_code == 404
    assert (await client.get(f"/v1/traces/{uuid4()}")).status_code == 404


LONG_OUTPUT = "Order ORD-123 is dispatched. " + "x" * 60_000


async def test_ingestion_key_works_with_generated_security_dependencies(http_client):
    client, _ = http_client
    client.headers.pop("authorization")
    key = {"X-Evalscore-Ingestion-Key": "integration-ingestion-key"}
    response = await client.post("/v1/traces", json=[a_logging_event()], headers=key)
    assert response.status_code == 200, response.text
    assert (await client.get("/v1/traces", headers=key)).status_code == 401
    assert (await client.post("/v1/traces", json=[a_logging_event()])).status_code == 401


_CONTRACT = yaml.safe_load(
    (Path(__file__).parents[2] / "contracts/open_api/avh-evalscore-api.yml").read_text()
)
_CONTRACT_URI = "urn:evalscore:contract"
_REGISTRY = Registry().with_resource(
    _CONTRACT_URI, Resource.from_contents(_CONTRACT, default_specification=DRAFT4)
)


async def _validate_contract_response(response: httpx.Response) -> None:
    """Validate successful JSON responses against the source OpenAPI, not generated models."""
    if (
        response.status_code == 204
        or response.status_code >= 300
        or response.headers.get("content-type") != "application/json"
    ):
        return
    await response.aread()
    for path, operations in _CONTRACT["paths"].items():
        if not re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", path), response.request.url.path):
            continue
        method = response.request.method.lower()
        status = str(response.status_code)
        # Resolve the original schema within the complete contract document.
        pointer = path.replace("~", "~0").replace("/", "~1")
        assert status in operations[method]["responses"]
        location = f"{_CONTRACT_URI}#/paths/{pointer}/{method}/responses/{status}"
        schema = {"$ref": f"{location}/content/application~1json/schema"}
        OAS30Validator(schema, registry=_REGISTRY, format_checker=oas30_format_checker).validate(
            response.json()
        )
        return
    pytest.fail(f"Response has no contract operation: {response.request.url.path}")


class ControlledTarget:
    def __init__(self) -> None:
        self.block = False
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.prompts: list[object] = []

    def resolve(self, evaluation: Evaluation) -> TargetInvokerPort:
        return self

    async def invoke(
        self,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        cancellation: asyncio.Event,
        *,
        prompt: object = None,
    ) -> TargetInvocationResult:
        self.prompts.append(prompt)
        if self.block:
            self.started.set()
            await self.release.wait()
        trace = a_trace()
        long_step = replace(trace.steps[0], output="y" * 60_000)
        return TargetInvocationResult(
            output=LONG_OUTPUT, trace=replace(trace, steps=(long_step, *trace.steps[1:]))
        )


class StubJudge:
    async def evaluate(
        self,
        run_id: UUID,
        evaluation: Evaluation,
        evaluation_case: EvaluationCase,
        invocation: TargetInvocationResult,
        attempt: int,
        cancellation: asyncio.Event,
    ) -> EvaluationResult:
        return replace(
            a_result(),
            identifier=uuid4(),
            run_id=run_id,
            case_id=evaluation_case.identifier,
            output=invocation.output,
            attempt=attempt,
        )


class StubOptimizer:
    async def optimize(self, job):
        return (
            tuple(PromptMessage(m.role, m.content + " Be precise.") for m in job.base_messages),
        )


class StubAvailability:
    async def check(
        self, evaluation: Evaluation, *, include_target: bool = True
    ) -> EvaluationAvailability:
        return EvaluationAvailability(checks=())


@pytest_asyncio.fixture
async def http_client(
    integration_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[httpx.AsyncClient, ControlledTarget]]:
    target = ControlledTarget()

    class ExternalAdaptersModule(Module):
        def configure(self) -> None:
            self.bind(TargetInvokerResolverPort, to_instance=target)
            self.bind(EvaluationEnginePort, to_instance=StubJudge())
            self.bind(EvaluationAvailabilityPort, to_instance=StubAvailability())
            self.bind(PromptOptimizerPort, to_instance=StubOptimizer())
            self.bind(ArenaJudgePort, to_instance=StubArenaJudge())
            self.bind(
                ProfileCatalogPort,
                to_instance=ProviderProfileCatalogAdapter(ProviderProfilesSettings(_env_file=None)),
            )
            self.bind(RemotePromptRegistryPort, to_instance=StubRemotePromptRegistry())

    url = integration_engine.url
    for key, value in {
        "DATABASE_HOST": url.host,
        "DATABASE_PORT": str(url.port or 5432),
        "DATABASE_NAME": url.database,
        "DATABASE_USER": url.username,
        "DATABASE_PASSWORD": url.password or "",
        "AUTH_ISSUER": "https://issuer.example",
        "AUTH_AUDIENCE": "evalscore",
        "AUTH_JWKS_URL": "https://issuer.example/jwks",
        "AUTH_MOCK_ENABLED": "false",
        "AUTH_INGESTION_API_KEY": "integration-ingestion-key",
        "WORKER_IDLE_POLL_SECONDS": "0.01",
    }.items():
        assert value is not None
        monkeypatch.setenv(key, value)
    injector = Injector([DomainModule, DatabaseModule, SystemModule, ExternalAdaptersModule])
    monkeypatch.setattr(container, "_injector", injector)

    async def authenticate(
        self: JwtAuthenticator, authorization: str | None
    ) -> AuthenticatedPrincipal:
        if not authorization:
            from evalscore.infrastructure.adapters.input.http.security import AuthenticationError

            raise AuthenticationError("missing bearer token")
        return AuthenticatedPrincipal(
            subject="integration-user", claims={"sub": "integration-user"}
        )

    monkeypatch.setattr(JwtAuthenticator, "authenticate", authenticate)
    application = create_application()
    try:
        async with (
            application.router.lifespan_context(application),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=application),
                base_url="https://evalscore.test",
                headers={"Authorization": "Bearer integration-test"},
                event_hooks={"response": [_validate_contract_response]},
            ) as client,
        ):
            try:
                yield client, target
            finally:
                target.release.set()
    finally:
        target.release.set()
        await injector.inject(PostgresDatabaseConfiguration).dispose()


async def _wait_for_status(client: httpx.AsyncClient, run_id: str, status: str) -> dict:
    async with asyncio.timeout(10):
        while True:
            response = await client.get(f"/v1/evaluation-runs/{run_id}")
            assert response.status_code == 200, response.text
            payload = response.json()
            if payload["status"] == status:
                return payload
            assert payload["status"] not in {"FAILED", "CANCELLED"}, payload
            await asyncio.sleep(0.01)


JUDGE = {"profile": "judge", "model": "openai/gpt-4.1-mini"}


def _metric(identifier: str, kind: str, params: dict | None = None, weight: float = 1.0) -> dict:
    return {
        "id": identifier,
        "kind": kind,
        "params": params or {},
        "weight": weight,
        "threshold": 0.8,
    }


G_EVAL = _metric("accuracy", "G_EVAL", {"criteria": "The answer must be accurate."})


AGENT_TARGET = {
    "kind": "LITELLM",
    "profile": "runtime",
    "model": "openai/gpt-4.1-mini",
    "parameters": {"temperature": 0.0, "maxTokens": 256, "topP": 1.0, "seed": 42},
    "toolset": [
        {
            "name": "get_order",
            "description": "Returns the status of an order.",
            "parameters": {"type": "object", "properties": {"orderId": {"type": "string"}}},
            "responses": [{"arguments": {"orderId": "A-1"}, "output": '{"status":"SHIPPED"}'}],
            "defaultOutput": '{"error":"order not found"}',
        }
    ],
    "maxAgentTurns": 3,
}


@pytest.mark.parametrize(
    ("target_payload", "scorecard"),
    [
        ({"kind": "HTTP", "profile": "runtime"}, {"judge": JUDGE, "metrics": [G_EVAL]}),
        (
            AGENT_TARGET,
            {
                "judge": JUDGE,
                "metrics": [
                    G_EVAL,
                    _metric("exact", "EXACT_MATCH", weight=2.0),
                ],
            },
        ),
        (
            {"kind": "AILLM_RUNTIME", "profile": "runtime", "model": "openai/gpt-4.1-mini"},
            {"judge": JUDGE, "metrics": [_metric("relevancy", "ANSWER_RELEVANCY")]},
        ),
        (
            {"kind": "HTTP", "profile": "runtime"},
            {"metrics": [_metric("pattern", "PATTERN_MATCH", {"pattern": "ORD-[0-9]+"})]},
        ),
    ],
    ids=["http-g-eval", "litellm-mixed", "aillm-answer-relevancy", "http-without-judge"],
)
async def test_http_authoring_execution_results_and_cancellation(
    http_client, target_payload: dict, scorecard: dict
) -> None:
    client, target = http_client

    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Order support",
            "target": target_payload,
            "scorecard": scorecard,
            "repetitions": 1,
            "concurrency": 1,
        },
    )
    assert response.status_code == 201, response.text
    evaluation = response.json()
    assert evaluation["name"] == "Order support"
    assert evaluation["target"] == target_payload
    assert evaluation["scorecard"] == scorecard
    evaluation_id = evaluation["id"]
    response = await client.get(f"/v1/evaluations/{evaluation_id}")
    assert response.status_code == 200, response.text
    assert response.json()["target"] == target_payload
    assert response.json()["scorecard"] == scorecard
    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={
            "kind": "TRAJECTORY",
            "input": "Where is my order?",
            "expectedOutput": "Order ORD-123 is dispatched.",
            "trajectory": {
                "expectedSteps": [{"kind": "TOOL", "name": "get_order"}],
                "forbiddenSteps": [{"kind": "AGENT", "name": "billing"}],
                "strictOrder": True,
            },
        },
    )
    assert response.status_code == 201, response.text
    evaluation_case = response.json()
    assert evaluation_case["kind"] == "TRAJECTORY"
    case_id = evaluation_case["id"]
    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]

    completed = await _wait_for_status(client, run_id, "COMPLETED")

    assert completed["snapshot"]["name"] == "Order support"
    assert completed["snapshot"]["target"] == target_payload
    assert completed["snapshot"]["scorecard"] == scorecard
    assert len(completed["results"]) == 1
    metric_score = completed["results"][0]["metricScores"][0]
    assert metric_score["judgeTrace"]["steps"][0]["kind"] == "MODEL"
    response = await client.get(f"/v1/evaluation-runs/{run_id}/results")
    assert response.status_code == 200, response.text
    results = response.json()
    assert results["pagination"]["total"] == 1
    result = results["data"][0]
    assert result["caseId"] == case_id
    assert result["score"] == 1.0
    assert result["passed"] is True
    assert result["trace"]["steps"][0]["name"] == "get_order"
    judge_step = result["metricScores"][0]["judgeTrace"]["steps"][0]
    assert judge_step["input"] == '{"prompt": "Judge the answer"}'
    assert judge_step["output"] == '{"score": 1}'
    assert judge_step["metadata"] == {"role": "judge"}
    assert result["trajectory"]["passed"] is True
    assert len(result["output"]) == 5000
    assert result["outputTruncated"] is True
    assert len(result["trace"]["steps"][0]["output"]) == 5000
    assert result["trace"]["steps"][0]["truncated"] is True
    response = await client.get(f"/v1/evaluation-runs/{run_id}/results/{result['id']}/trace")
    assert response.status_code == 200, response.text
    complete = response.json()
    assert complete["output"] == LONG_OUTPUT
    assert complete["outputTruncated"] is False
    assert complete["trace"]["steps"][0]["output"] == "y" * 60_000
    assert complete["trace"]["steps"][0]["truncated"] is False
    assert complete["metricTraces"][0]["metricId"] == "accuracy"
    assert complete["metricTraces"][0]["trace"]["steps"][0]["metadata"] == {"role": "judge"}
    response = await client.get(f"/v1/evaluation-runs/{run_id}/results/{uuid4()}/trace")
    assert response.status_code == 404, response.text
    assert result["usage"]["judge"]["modelCalls"] == 1
    assert result["usage"]["target"]["modelCalls"] == 0
    response = await client.get("/v1/catalog/metrics")
    assert response.status_code == 200, response.text
    catalog = {metric["kind"]: metric for metric in response.json()["data"]}
    assert len(catalog) == 35
    assert catalog["G_EVAL"]["requiresJudge"] is True
    assert catalog["EXACT_MATCH"]["requiresJudge"] is False
    response = await client.get("/health/ready")
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "UP", "checks": [{"name": "database", "status": "UP"}]}
    for path in (
        "/v1/evaluations",
        f"/v1/evaluations/{evaluation_id}/cases",
        f"/v1/evaluations/{evaluation_id}/runs",
        f"/v1/evaluations/{evaluation_id}/cases/{case_id}/runs",
    ):
        response = await client.get(path)
        assert response.status_code == 200, response.text
        assert response.json()["pagination"]["total"] == 1
    response = await client.patch(
        f"/v1/evaluations/{evaluation_id}", json={"description": "Updated description"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["description"] == "Updated description"
    assert response.json()["name"] == "Order support"
    assert response.json()["target"] == target_payload
    assert response.json()["scorecard"] == scorecard
    response = await client.post(f"/v1/evaluation-runs/{run_id}/cancellations")
    assert response.status_code == 409, response.text
    assert response.headers["content-type"] == "application/problem+json"
    target.block = True
    response = await client.post(f"/v1/evaluations/{evaluation_id}/cases/{case_id}/runs")
    assert response.status_code == 202, response.text
    cancelled_id = response.json()["id"]
    async with asyncio.timeout(10):
        await target.started.wait()
    response = await client.post(f"/v1/evaluation-runs/{cancelled_id}/cancellations")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "CANCELLED"
    target.release.set()
    response = await client.get(f"/v1/evaluation-runs/{cancelled_id}")
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "CANCELLED"


@pytest.mark.parametrize(
    ("path", "expected_status"),
    [
        ("/v1/evaluations/not-a-uuid", 422),
        ("/v1/evaluations/00000000-0000-0000-0000-000000000099", 404),
    ],
    ids=["invalid-identifier", "missing-evaluation"],
)
async def test_http_errors_use_problem_details(
    http_client, path: str, expected_status: int
) -> None:
    client, _ = http_client

    response = await client.get(path)

    assert response.status_code == expected_status
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["status"] == expected_status
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize(
    ("target", "scorecard", "problem_type"),
    [
        (
            {"kind": "HTTP", "profile": "runtime"},
            {"judge": JUDGE, "metrics": [_metric("a", "G_EVAL")]},
            "/problems/validation-error",
        ),
        (
            {"kind": "AILLM_RUNTIME", "profile": "runtime"},
            {"judge": JUDGE, "metrics": [_metric("toxicity", "TOXICITY")]},
            "/problems/request-validation",
        ),
        (
            {"kind": "HTTP", "profile": "runtime"},
            {"metrics": [G_EVAL]},
            "/problems/judge-required",
        ),
    ],
    ids=["g-eval-requires-criteria", "aillm-requires-model", "judged-metric-requires-judge"],
)
async def test_http_rejects_incomplete_configuration_without_persisting_evaluation(
    http_client, target: dict[str, str], scorecard: dict, problem_type: str
) -> None:
    client, _ = http_client

    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Invalid configuration",
            "target": target,
            "scorecard": scorecard,
        },
    )

    assert response.status_code == 422, response.text
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["type"] == problem_type
    response = await client.get("/v1/evaluations")
    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 0


NDJSON = {"Content-Type": "application/x-ndjson"}
CASE_RECORDS = [
    {
        "kind": "SINGLE_TURN",
        "input": "Where is my order?",
        "expectedOutput": "Dispatched.",
        "variables": {"customerName": "Ada"},
        "context": ["Orders ship within 24 hours."],
        "retrievalContext": ["ORD-123 left the warehouse."],
        "expectedTools": [{"name": "get_order", "arguments": {"orderId": "ORD-123"}}],
        "tags": ["orders"],
    },
    {
        "kind": "MULTI_TURN",
        "messages": [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello, how can I help?"},
        ],
    },
    {
        "kind": "TRAJECTORY",
        "input": "Find the order.",
        "trajectory": {"expectedSteps": [{"kind": "TOOL", "name": "get_order"}]},
    },
]


async def _create_evaluation(client: httpx.AsyncClient) -> str:
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Bulk cases",
            "target": {"kind": "HTTP", "profile": "runtime"},
            "scorecard": {"judge": JUDGE, "metrics": [G_EVAL]},
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def test_http_rejects_explicit_null_in_patch_as_request_validation(http_client) -> None:
    client, _ = http_client
    evaluation_id = await _create_evaluation(client)

    response = await client.patch(f"/v1/evaluations/{evaluation_id}", json={"name": None})

    assert response.status_code == 422, response.text
    assert response.json()["type"] == "/problems/request-validation"


async def test_http_rejects_inverted_score_bounds_as_request_validation(http_client) -> None:
    client, _ = http_client

    response = await client.get(
        "/v1/evaluation-runs/00000000-0000-0000-0000-000000000099/results",
        params={"minScore": 0.8, "maxScore": 0.2},
    )

    assert response.status_code == 422, response.text
    assert response.json()["type"] == "/problems/request-validation"


def _jsonl(*records: object) -> bytes:
    return "".join(f"{json.dumps(record)}\n" for record in records).encode()


async def test_http_imports_and_exports_cases_as_jsonl(http_client) -> None:
    client, _ = http_client
    evaluation_id = await _create_evaluation(client)

    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases:import",
        content=_jsonl(*CASE_RECORDS),
        headers=NDJSON,
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"importedCount": 3}

    response = await client.get(f"/v1/evaluations/{evaluation_id}/cases:export")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/x-ndjson")
    exported = [json.loads(line) for line in response.text.splitlines()]
    assert [record["kind"] for record in exported] == ["SINGLE_TURN", "MULTI_TURN", "TRAJECTORY"]
    assert {key: exported[0][key] for key in CASE_RECORDS[0]} == CASE_RECORDS[0]
    assert not {"id", "createdAt", "updatedAt"} & set(exported[0])

    other_id = await _create_evaluation(client)
    response = await client.post(
        f"/v1/evaluations/{other_id}/cases:import", content=response.content, headers=NDJSON
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"importedCount": 3}


@pytest.mark.parametrize(
    ("document", "content_type", "expected_status", "problem_type"),
    [
        (b'{"kind": "SINGLE_TURN"', "application/x-ndjson", 400, "/problems/invalid-jsonl"),
        (
            _jsonl(CASE_RECORDS[0], {"kind": "SINGLE_TURN", "input": "x", "tags": ["a", "a"]}),
            "application/x-ndjson",
            422,
            "/problems/invalid-evaluation-case",
        ),
        (_jsonl(CASE_RECORDS[0]), "application/json", 415, "/problems/unsupported-media-type"),
        (b" " * (5 * 1024 * 1024 + 1), "application/x-ndjson", 413, "/problems/payload-too-large"),
    ],
    ids=["malformed", "invalid-case", "wrong-media-type", "too-large"],
)
async def test_http_rejected_import_adds_no_cases(
    http_client, document: bytes, content_type: str, expected_status: int, problem_type: str
) -> None:
    client, _ = http_client
    evaluation_id = await _create_evaluation(client)

    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases:import",
        content=document,
        headers={"Content-Type": content_type},
    )

    assert response.status_code == expected_status, response.text
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["type"] == problem_type
    response = await client.get(f"/v1/evaluations/{evaluation_id}/cases")
    assert response.json()["pagination"]["total"] == 0


async def test_http_import_into_missing_evaluation_returns_not_found(http_client) -> None:
    client, _ = http_client

    response = await client.post(
        f"/v1/evaluations/{uuid4()}/cases:import", content=_jsonl(*CASE_RECORDS), headers=NDJSON
    )

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


PROMPT_MESSAGES = [{"role": "system", "content": "You help {{customerName}}."}]


async def test_http_prompt_registry_pins_prompt_version_in_runs(http_client) -> None:
    client, target = http_client
    name = f"support-agent-{uuid4()}"

    response = await client.post("/v1/prompts", json={"name": name, "messages": PROMPT_MESSAGES})
    assert response.status_code == 201, response.text
    prompt = response.json()
    assert prompt["latestVersion"] == 1
    prompt_id = prompt["id"]
    response = await client.post("/v1/prompts", json={"name": name, "messages": PROMPT_MESSAGES})
    assert response.status_code == 409, response.text
    assert response.headers["content-type"] == "application/problem+json"
    response = await client.post(
        f"/v1/prompts/{prompt_id}/versions",
        json={"messages": [{"role": "system", "content": "Be brief with {{customerName}}."}]},
    )
    assert response.status_code == 201, response.text
    version = response.json()
    assert (version["version"], version["author"]) == (2, "integration-user")
    assert version["variables"] == ["customerName"]
    response = await client.get(f"/v1/prompts/{prompt_id}/versions", params={"order": "ASC"})
    assert response.status_code == 200, response.text
    assert [item["version"] for item in response.json()["data"]] == [1, 2]
    response = await client.patch(f"/v1/prompts/{prompt_id}", json={"description": "Support"})
    assert response.status_code == 200, response.text
    assert (response.json()["name"], response.json()["description"]) == (name, "Support")

    target_payload = {
        "kind": "LITELLM",
        "profile": "runtime",
        "model": "openai/gpt-4.1-mini",
        "prompt": {"source": "LOCAL", "promptId": prompt_id},
    }
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Prompted support",
            "target": target_payload,
            "scorecard": {"metrics": [_metric("exact", "EXACT_MATCH")]},
        },
    )
    assert response.status_code == 201, response.text
    evaluation_id = response.json()["id"]
    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={"kind": "SINGLE_TURN", "input": "Hi", "expectedOutput": "Hello"},
    )
    assert response.status_code == 201, response.text
    case_id = response.json()["id"]
    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    assert response.status_code == 422, response.text
    assert "customerName" in response.json()["detail"]
    response = await client.patch(
        f"/v1/evaluations/{evaluation_id}/cases/{case_id}",
        json={
            "kind": "SINGLE_TURN",
            "input": "Hi",
            "expectedOutput": "Hello",
            "variables": {"customerName": "Ana"},
        },
    )
    assert response.status_code == 200, response.text

    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    assert response.status_code == 202, response.text
    completed = await _wait_for_status(client, response.json()["id"], "COMPLETED")

    assert completed["snapshot"]["target"]["prompt"] == {
        "source": "LOCAL",
        "promptId": prompt_id,
        "version": 2,
    }
    snapshot = completed["promptSnapshot"]
    assert (snapshot["version"], snapshot["name"]) == (2, name)
    assert snapshot["messages"] == [
        {"role": "system", "content": "Be brief with {{customerName}}."}
    ]
    assert target.prompts[-1].version == 2


async def _create_comparison_evaluation(client: httpx.AsyncClient) -> str:
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Phase 5 regression suite",
            "target": {"kind": "HTTP", "profile": "runtime"},
            "scorecard": {"judge": JUDGE, "metrics": [G_EVAL]},
            "repetitions": 1,
            "concurrency": 1,
        },
    )
    assert response.status_code == 201, response.text
    evaluation_id = response.json()["id"]
    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={"kind": "SINGLE_TURN", "input": "Where is my order?", "expectedOutput": "Shipped"},
    )
    assert response.status_code == 201, response.text
    return evaluation_id


async def _start_comparison_run(client: httpx.AsyncClient, evaluation_id: str) -> str:
    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    assert response.status_code == 202, response.text
    return response.json()["id"]


async def test_http_baseline_comparison_and_gate_lifecycle(http_client) -> None:
    client, _ = http_client
    evaluation_id = await _create_comparison_evaluation(client)
    settings = f"/v1/evaluations/{evaluation_id}"
    for suffix in ("baseline", "gate-policy"):
        response = await client.get(f"{settings}/{suffix}")
        assert response.status_code == 404
    baseline_id = await _start_comparison_run(client, evaluation_id)
    await _wait_for_status(client, baseline_id, "COMPLETED")
    run_id = await _start_comparison_run(client, evaluation_id)
    await _wait_for_status(client, run_id, "COMPLETED")
    run_path = f"/v1/evaluation-runs/{run_id}"
    assert (await client.get(f"{run_path}/gate")).status_code == 404
    assert (await client.get(f"{run_path}/comparison")).status_code == 422

    response = await client.put(f"{settings}/baseline", json={"runId": baseline_id})
    assert response.status_code == 200, response.text
    assert response.json()["runId"] == baseline_id
    assert (await client.get(f"{settings}/baseline")).json() == response.json()
    response = await client.get(f"{run_path}/comparison")
    assert response.status_code == 200, response.text
    comparison = response.json()
    assert "gate" not in comparison
    assert comparison["baselineRunId"] == baseline_id
    assert comparison["summary"]["scoreDelta"] == 0
    assert comparison["summary"]["candidate"]["attempts"] == {
        "total": 1,
        "passed": 1,
        "failed": 0,
        "errored": 0,
    }
    assert comparison["metrics"][0]["metricId"] == "accuracy"
    assert comparison["cases"][0]["change"] == "UNCHANGED"
    assert comparison["significance"]["sharedCases"] == 1
    assert comparison["significance"]["significant"] is False

    policy = {"minPassRate": 1, "maxScoreDrop": 0, "requiredMetrics": ["accuracy"]}
    response = await client.put(f"{settings}/gate-policy", json=policy)
    assert response.status_code == 200, response.text
    assert response.json()["errorPolicy"] == "FAIL"
    assert (await client.get(f"{settings}/gate-policy")).json() == response.json()
    response = await client.get(f"{run_path}/gate")
    assert response.status_code == 200, response.text
    verdict = response.json()
    assert verdict["verdict"] == "PASS"
    assert [check["status"] for check in verdict["checks"]] == ["PASSED"] * 3
    assert (await client.get(f"{run_path}/comparison")).json()["gate"] == verdict

    response = await client.get(f"{run_path}/comparison", params={"baselineRunId": run_id})
    assert response.status_code == 200, response.text
    assert response.json()["gate"]["baselineRunId"] == run_id
    assert (await client.get(f"{settings}/baseline")).json()["runId"] == baseline_id
    response = await client.put(f"{settings}/gate-policy", json={"maxScoreDrop": 0})
    assert response.status_code == 200
    assert response.json()["minPassRate"] is None
    assert response.json()["requiredMetrics"] == []
    assert (await client.delete(f"{settings}/baseline")).status_code == 204
    verdict = (await client.get(f"{run_path}/gate")).json()
    assert verdict["verdict"] == "PASS"
    assert verdict["checks"][0]["status"] == "SKIPPED"
    assert "baselineRunId" not in verdict
    assert "metricId" not in verdict["checks"][0]
    assert verdict["checks"][0]["actual"] is None
    assert (await client.delete(f"{settings}/gate-policy")).status_code == 204
    for suffix in ("baseline", "gate-policy"):
        assert (await client.delete(f"{settings}/{suffix}")).status_code == 404
        assert (await client.get(f"{settings}/{suffix}")).status_code == 404


async def test_http_comparison_rejects_missing_foreign_and_unfinished_runs(http_client) -> None:
    client, target = http_client
    evaluation_id = await _create_comparison_evaluation(client)
    other_id = await _create_comparison_evaluation(client)
    foreign_run = await _start_comparison_run(client, other_id)
    await _wait_for_status(client, foreign_run, "COMPLETED")
    settings = f"/v1/evaluations/{evaluation_id}"
    for invalid_policy in (
        {},
        {"minPassRate": 1.1},
        {"requiredMetrics": ["unknown"]},
        {"requiredMetrics": ["accuracy", "accuracy"]},
    ):
        response = await client.put(f"{settings}/gate-policy", json=invalid_policy)
        assert response.status_code == 422, response.text
        assert response.headers["content-type"] == "application/problem+json"
    assert (await client.get(f"{settings}/gate-policy")).status_code == 404
    assert (
        await client.put(f"{settings}/baseline", json={"runId": foreign_run})
    ).status_code == 422
    assert (
        await client.put(f"{settings}/baseline", json={"runId": str(uuid4())})
    ).status_code == 404
    assert (await client.put(f"{settings}/gate-policy", json={"minPassRate": 1})).status_code == 200
    target.block = True
    run_id = await _start_comparison_run(client, evaluation_id)
    await _wait_for_status(client, run_id, "RUNNING")
    response = await client.put(f"{settings}/baseline", json={"runId": run_id})
    assert response.status_code == 409, response.text
    for path in (
        f"/v1/evaluation-runs/{run_id}/gate",
        f"/v1/evaluation-runs/{run_id}/comparison?baselineRunId={run_id}",
    ):
        response = await client.get(path)
        assert response.status_code == 409, response.text
        assert response.json()["type"] == "/problems/evaluation-run-not-completed"
    target.release.set()
    await _wait_for_status(client, run_id, "COMPLETED")
    response = await client.get(
        f"/v1/evaluation-runs/{run_id}/comparison", params={"baselineRunId": foreign_run}
    )
    assert response.status_code == 422
    for suffix in ("gate", "comparison"):
        assert (await client.get(f"/v1/evaluation-runs/{uuid4()}/{suffix}")).status_code == 404


@pytest.mark.parametrize("arena", [False, True])
async def test_http_experiment_executes_variants_and_returns_leaderboard(
    http_client, arena
) -> None:
    client, target = http_client
    evaluation_id = await _create_comparison_evaluation(client)
    target.block = True
    payload = {
        "name": "Compare targets",
        "evaluationId": evaluation_id,
        "baselineVariant": "base",
        "repetitions": 2,
        "variants": [
            {"name": name, "target": {"kind": "HTTP", "profile": name}} for name in ("base", "fast")
        ],
    }
    if arena:
        payload["arena"] = {"criteria": "Prefer the more accurate answer."}
    response = await client.post("/v1/experiments", json=payload)
    assert response.status_code == 202, response.text
    experiment = response.json()
    experiment_id = experiment["id"]
    path = f"/v1/experiments/{experiment_id}"
    response = await client.get(f"{path}/leaderboard")
    assert response.status_code == 409, response.text
    assert response.json()["type"] == "/problems/experiment-not-finished"
    response = await client.get(
        "/v1/experiments", params={"evaluationId": evaluation_id, "limit": 1}
    )
    assert response.status_code == 200, response.text
    assert response.json()["pagination"]["total"] == 1
    assert response.json()["data"][0]["id"] == experiment_id
    target.release.set()
    for variant in experiment["variants"]:
        run = await _wait_for_status(client, variant["runId"], "COMPLETED")
        assert run["snapshot"]["target"]["profile"] == variant["name"]
        assert run["summary"]["total"] == 2
    async with asyncio.timeout(10):
        while True:
            response = await client.get(f"{path}/leaderboard")
            if response.status_code != 409:
                break
            await asyncio.sleep(0.01)
    assert response.status_code == 200, response.text
    board = response.json()
    assert board["ratingSource"] == ("ARENA" if arena else "SCORE")
    assert board["baselineVariant"] == "base"
    assert board["k"] == 2
    assert len(board["entries"]) == 2
    for entry in board["entries"]:
        assert entry["attempts"] == {"total": 2, "passed": 2, "failed": 0, "errored": 0}
        assert entry["passAtK"] == entry["passHatK"] == 1
        assert entry["score"]["mean"] == 1
        assert entry["elo"] is not None
    assert (await client.get(path)).json()["status"] == "COMPLETED"
    response = await client.get("/v1/experiments", params={"evaluationId": str(uuid4())})
    assert response.status_code == 200
    assert response.json()["data"] == []


async def test_reliability_annotations_calibration_complete_http_flow(http_client) -> None:
    """Exercise the worker, database, generated routes and original OpenAPI schemas."""
    client, target = http_client
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Human calibration",
            "target": {"kind": "HTTP", "profile": "runtime"},
            "scorecard": {"judge": JUDGE, "metrics": [G_EVAL]},
            "repetitions": 2,
            "concurrency": 1,
        },
    )
    assert response.status_code == 201, response.text
    evaluation_id = response.json()["id"]
    response = await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={
            "kind": "SINGLE_TURN",
            "input": "Order status?",
            "expectedOutput": "Dispatched",
        },
    )
    assert response.status_code == 201, response.text
    target.block = True
    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    assert response.status_code == 202, response.text
    run_id = response.json()["id"]
    base = f"/v1/evaluation-runs/{run_id}"
    for suffix in ("reliability", "calibration"):
        response = await client.get(f"{base}/{suffix}")
        assert response.status_code == 409, response.text
    target.release.set()
    await _wait_for_status(client, run_id, "COMPLETED")
    results = (await client.get(f"{base}/results")).json()["data"]
    assert len(results) == 2
    for k in (1, 2):
        response = await client.get(f"{base}/reliability", params={"k": k})
        assert response.status_code == 200, response.text
        assert response.json()["k"] == k
        assert response.json()["cases"][0]["attempts"] == 2
        assert response.json()["passAtK"] == response.json()["passHatK"] == 1
    for k in (0, 3, 101):
        assert (await client.get(f"{base}/reliability", params={"k": k})).status_code == 422
    report = (await client.get(f"{base}/calibration")).json()["metrics"][0]
    assert report["annotations"] == 0 and report["cohenKappa"] is None
    paths = [f"{base}/results/{result['id']}/annotations/accuracy" for result in results]
    for path in paths:
        assert (await client.get(path)).status_code == 404
        assert (await client.delete(path)).status_code == 404
        for invalid in ({}, {"comment": "no judgment"}, {"score": 2}, {"passed": "yes"}):
            assert (await client.put(path, json=invalid)).status_code == 422
        response = await client.put(
            path, json={"passed": True, "score": 0.9, "comment": "Human reviewed"}
        )
        assert response.status_code == 200, response.text
        assert (await client.get(path)).json() == response.json()
    report = (await client.get(f"{base}/calibration")).json()["metrics"][0]
    assert (report["annotations"], report["labeledPairs"], report["scoredPairs"]) == (2, 2, 2)
    assert report["confusion"]["truePositive"] == 2
    assert report["agreement"] == report["suggestedAgreement"] == 1
    assert report["cohenKappa"] is None and report["spearman"] is None
    # Replacement clears omitted fields, preserving false and zero rather than treating as absent.
    response = await client.put(paths[0], json={"passed": False, "score": 0})
    assert response.status_code == 200, response.text
    assert response.json()["passed"] is False and response.json()["comment"] is None
    report = (await client.get(f"{base}/calibration")).json()["metrics"][0]
    assert report["agreement"] == 0.5 and report["cohenKappa"] == 0
    assert report["confusion"]["falsePositive"] == 1
    assert (await client.put(paths[0], json={"score": 0.2})).status_code == 200
    report = (await client.get(f"{base}/calibration")).json()["metrics"][0]
    assert report["labeledPairs"] == 1 and report["scoredPairs"] == 2
    assert (await client.delete(paths[0])).status_code == 204
    assert (await client.get(paths[0])).status_code == 404
    report = (await client.get(f"{base}/calibration")).json()["metrics"][0]
    assert report["annotations"] == 1
    # Results from another run cannot be annotated through this run's URL.
    other = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    other_id = other.json()["id"]
    await _wait_for_status(client, other_id, "COMPLETED")
    response = await client.put(paths[1].replace(run_id, other_id), json={"passed": True})
    assert response.status_code == 404
    response = await client.put(paths[1].replace("accuracy", "unknown"), json={"passed": True})
    assert response.status_code == 404
    assert (await client.get(f"/v1/evaluation-runs/{uuid4()}/calibration")).status_code == 404
    assert (await client.get(f"{base}/results")).json()["data"] == results
    aggregate = await client.get(f"/v1/evaluations/{evaluation_id}/calibration")
    assert aggregate.status_code == 200, aggregate.text
    assert aggregate.json()["runIds"] == [run_id]
    assert aggregate.json()["excludedRunIds"] == []
    assert aggregate.json()["metrics"][0]["annotations"] == 1
    # Editing the scorecard cannot retroactively reinterpret old judge evidence.
    response = await client.patch(
        f"/v1/evaluations/{evaluation_id}",
        json={
            "scorecard": {"judge": JUDGE, "metrics": [{**G_EVAL, "threshold": 0.1}]},
        },
    )
    assert response.status_code == 200, response.text
    aggregate = (await client.get(f"/v1/evaluations/{evaluation_id}/calibration")).json()
    assert aggregate["runIds"] == [] and aggregate["excludedRunIds"] == [run_id]
    assert aggregate["metrics"][0]["annotations"] == 0
    assert (await client.get(f"{base}/calibration")).json()["metrics"][0]["annotations"] == 1
    assert (await client.get(f"/v1/evaluations/{uuid4()}/calibration")).status_code == 404


async def test_http_prompt_override_is_run_local_and_bodyless_scheduling_is_compatible(http_client):
    client, target = http_client
    prompt = (
        await client.post(
            "/v1/prompts",
            json={
                "name": f"ci-prompt-{uuid4()}",
                "messages": [{"role": "system", "content": "Be helpful."}],
            },
        )
    ).json()
    assert (
        await client.post(
            f"/v1/prompts/{prompt['id']}/versions",
            json={
                "messages": [{"role": "system", "content": "Be brief."}],
            },
        )
    ).status_code == 201
    original_ref = {"source": "LOCAL", "promptId": prompt["id"], "version": 2}
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "CI prompt override",
            "target": {
                "kind": "LITELLM",
                "profile": "runtime",
                "model": "openai/gpt-4.1-mini",
                "prompt": original_ref,
            },
            "scorecard": {"judge": JUDGE, "metrics": [G_EVAL]},
        },
    )
    assert response.status_code == 201, response.text
    evaluation_id = response.json()["id"]
    base = f"/v1/evaluations/{evaluation_id}"
    assert (
        await client.post(
            f"{base}/cases",
            json={
                "kind": "SINGLE_TURN",
                "input": "Hello",
                "expectedOutput": "Hi",
            },
        )
    ).status_code == 201
    override = {**original_ref, "version": 1}
    response = await client.post(f"{base}/runs", json={"promptRef": override})
    assert response.status_code == 202, response.text
    completed = await _wait_for_status(client, response.json()["id"], "COMPLETED")
    assert completed["snapshot"]["target"]["prompt"] == override
    assert completed["promptSnapshot"]["version"] == 1
    assert target.prompts[-1].version == 1
    assert (await client.get(base)).json()["target"]["prompt"] == original_ref
    for kwargs in ({}, {"json": {}}):
        response = await client.post(f"{base}/runs", **kwargs)
        assert response.status_code == 202, response.text
        assert response.json()["promptSnapshot"]["version"] == 2
    for invalid in (
        {"promptRef": None},
        {"promptRef": {**override, "version": 99}},
        {"promptRef": {**override, "promptId": str(uuid4())}},
    ):
        response = await client.post(f"{base}/runs", json=invalid)
        assert response.status_code == 422, response.text
    response = await client.post(
        f"{base}/runs",
        json={
            "promptRef": {"source": "LITELLM", "promptId": "missing-remote", "version": 1},
        },
    )
    assert response.status_code == 422, response.text
    assert (await client.get(base)).json()["target"]["prompt"] == original_ref
    http_evaluation_id = await _create_comparison_evaluation(client)
    response = await client.post(
        f"/v1/evaluations/{http_evaluation_id}/runs", json={"promptRef": override}
    )
    assert response.status_code == 422, response.text

    from evalscore.application.services.prompts import RemotePrompt

    registry = container.get_injector().inject(RemotePromptRegistryPort)
    registry.prompts["ci-support.v3"] = RemotePrompt(
        "runtime", "ci-support.v3", 3, template="Be accurate."
    )
    response = await client.post(
        f"{base}/runs",
        json={
            "promptRef": {"source": "LITELLM", "promptId": "ci-support", "version": 3},
        },
    )
    assert response.status_code == 202, response.text
    remote = await _wait_for_status(client, response.json()["id"], "COMPLETED")
    assert remote["promptSnapshot"]["source"] == "LITELLM"
    assert remote["promptSnapshot"]["version"] == 3
    assert (await client.get(base)).json()["target"]["prompt"] == original_ref


async def test_optimizer_lifecycle_and_candidate_experiment_match_contract(
    http_client, monkeypatch
):
    """HTTP + DI + durable workers + PostgreSQL; only external provider calls are doubles."""
    from tests.mothers.experiments import a_scored_result

    async def failed_quality(
        self, run_id, evaluation, evaluation_case, invocation, attempt, cancellation
    ):
        return a_scored_result(
            0.1, case_id=evaluation_case.identifier, run_id=run_id, attempt=attempt
        )

    monkeypatch.setattr(StubJudge, "evaluate", failed_quality)
    client, _ = http_client
    prompt_response = await client.post(
        "/v1/prompts",
        json={
            "name": "Optimization base",
            "messages": [{"role": "system", "content": "Help accurately."}],
        },
    )
    assert prompt_response.status_code == 201, prompt_response.text
    prompt = prompt_response.json()
    base_ref = {"source": "LOCAL", "promptId": prompt["id"], "version": 1}
    response = await client.post(
        "/v1/evaluations",
        json={
            "name": "Optimization evaluation",
            "target": {
                "kind": "LITELLM",
                "profile": "runtime",
                "model": "model",
                "prompt": base_ref,
            },
            "scorecard": {"judge": JUDGE, "metrics": [G_EVAL]},
            "repetitions": 1,
            "concurrency": 1,
        },
    )
    assert response.status_code == 201, response.text
    evaluation_id = response.json()["id"]
    for number in range(3):
        response = await client.post(
            f"/v1/evaluations/{evaluation_id}/cases",
            json={
                "kind": "SINGLE_TURN",
                "input": f"Question {number}",
                "expectedOutput": "Answer",
            },
        )
        assert response.status_code == 201, response.text
    response = await client.post(f"/v1/evaluations/{evaluation_id}/runs")
    source = await _wait_for_status(client, response.json()["id"], "COMPLETED")
    response = await client.post(
        "/v1/prompt-optimizations",
        json={
            "sourceRunId": source["id"],
            "metricIds": ["accuracy"],
            "iterations": 1,
            "maxCandidates": 2,
        },
    )
    assert response.status_code == 202, response.text
    location = response.headers["Location"]
    async with asyncio.timeout(10):
        while True:
            job = (await client.get(location)).json()
            if job["status"] == "COMPLETED":
                break
            assert job["status"] != "FAILED", job
            await asyncio.sleep(0.01)
    assert len(job["trainingCaseIds"]) == 3
    assert job["basePromptRef"] == base_ref
    candidate = job["candidates"][0]
    assert candidate["changedFromBase"] is True
    ref = candidate["promptRef"]
    version = (await client.get(f"/v1/prompts/{ref['promptId']}/versions/{ref['version']}")).json()
    assert version["origin"] == "OPTIMIZER"
    assert version["messages"][0]["content"].endswith("Be precise.")
    listing = (
        await client.get("/v1/prompt-optimizations", params={"evaluationId": evaluation_id})
    ).json()
    assert listing["pagination"]["total"] == 1
    assert listing["data"][0]["id"] == job["id"]
    assert (await client.get(f"/v1/evaluations/{evaluation_id}")).json()["target"][
        "prompt"
    ] == base_ref
    # Edits after scheduling must not alter the candidate comparison's original dataset.
    await client.post(
        f"/v1/evaluations/{evaluation_id}/cases",
        json={"kind": "SINGLE_TURN", "input": "Added later"},
    )
    response = await client.post(f"{location}/experiments", json={"name": "Base versus candidates"})
    assert response.status_code == 202, response.text
    assert response.headers["Location"] == f"/v1/experiments/{response.json()['id']}"
    experiment = response.json()
    assert len(experiment["variants"]) == 2
    for variant in experiment["variants"]:
        run = await _wait_for_status(client, variant["runId"], "COMPLETED")
        assert run["summary"]["total"] == 3
    response = await client.get(f"/v1/experiments/{experiment['id']}/leaderboard")
    assert response.status_code == 200, response.text
    assert len(response.json()["entries"]) == 2
    for body in (
        {"sourceRunId": source["id"], "metricIds": ["unknown"]},
        {"sourceRunId": source["id"], "iterations": 0},
        {"sourceRunId": source["id"], "iterations": None},
    ):
        assert (await client.post("/v1/prompt-optimizations", json=body)).status_code == 422
    assert (await client.get(f"/v1/prompt-optimizations/{uuid4()}")).status_code == 404
    assert (await client.get("/v1/prompt-optimizations/not-a-uuid")).status_code == 422

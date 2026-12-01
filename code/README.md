# Evalscore Backend

Python backend for authoring deterministic LLM evaluation suites and executing
them asynchronously. The source OpenAPI contract is maintained in the
[`antoniovho/app-devtools`](https://github.com/antoniovho/app-devtools)
repository, under `apis/avh-evalscore/rest`.

The architecture keeps pure domain models in `domain/model/`, input and output ports
in `application/ports/`, use-case implementations in `application/use_cases/`,
and integrations in `infrastructure/adapters/`. No company framework is used.

Domain models are grouped by Evalscore functionality:

- `domain/model/evaluations/`: evaluation definitions, target/judge configuration,
  cases, and trajectory expectations.
- `domain/model/evaluation_runs/`: evaluation runs, their lifecycle, results,
  and trajectory checks.
- `domain/model/traces/`: provider-neutral execution traces and invocation results.
- `domain/model/exceptions/`: one exception per file, with direct module imports.

The Opyoid composition module remains at `domain/domain_module.py`; application
ports and use cases stay outside the pure model.

Domain failures inherit from `DomainException` and expose a stable `code`, an
`origin`, a safe `error_description`, and optional `provider_name` metadata.
Provider metadata is separate from the exception message and is not included
in HTTP problem responses. The `DomainError` catalog in
`domain/model/exceptions/error_codes_enum.py` defines codes and default messages;
`error_origin_enum.py` defines `USER`, `INTERNAL`, and `PROVIDER`. Existing
validation, missing-entity, and run-transition failures are user-origin errors;
unavailable evaluation providers are provider-origin errors. Custom descriptions
remain the exception message. This classification stays inside the domain:
HTTP problem bodies and their existing 400/404/409 status mapping are unchanged.

DeepEval is the evaluation engine. It exposes `G_EVAL`, `ANSWER_RELEVANCY`,
and `TOXICITY`. `G_EVAL` requires explicit `criteria`; the other metrics use
DeepEval's built-in rubric. The selected judge is supplied through DeepEval's
LiteLLM integration, so it can be an OpenAI, Anthropic, Gemini, Azure, local,
or LiteLLM Proxy model. Evalscore persists a sanitized `judgeTrace` alongside
the result whenever the judge invokes the model, making its score auditable.

Provider profiles reference only runtime secrets. Evaluation definitions persist
a profile name and model, never API keys or raw endpoints.

When a profile defines a LiteLLM Gateway URL, Evalscore checks its `/v1/models`
catalogue when a suite is created or updated and again immediately before a run.
The virtual key must be allowed to see both the selected judge model and, for a
LiteLLM target, the selected target model. HTTP targets are reported as
availability-unknown because their generic contract cannot expose an internal
model catalogue.

Every LiteLLM target invocation persists a sanitized `MODEL` trace step:
the OpenAI-compatible request (`model` and `messages`) and normalized response
(including any tool calls) are stored as evaluation evidence. HTTP targets can
return their complete multi-step trace envelope, including `MODEL`, `TOOL`, and
`AGENT` steps. This is the same request/response trace principle used by the
local playground, but modelled as a provider-neutral domain artifact so that
trajectory, tool-use, skills, and orchestration checks do not depend on a UI.
An `AILLM_RUNTIME` target profile additionally performs the runtime's complete
`tools/list → chat/completions → tools/call → chat/completions` loop and stores
the resulting `AGENT`, `MODEL`, and `TOOL` evidence. Its virtual key is read
only from `PROVIDERS_AILLM_RUNTIME_PROFILES`.

The public application mounts the generated `avh_evalscore_server` routers.
`EvaluationsController` and `EvaluationRunsController` implement their base
interfaces and delegate only to application ports; `EvaluationRestMapper` is
the explicit boundary between generated transport types and domain values.
The generated routers are mounted directly with FastAPI `include_router`.
The generated `RootModel` types handle `oneOf` request and response JSON
without exposing wrapper metadata, while native validation preserves omitted
fields in partial updates.

REST exception handling lives in
`infrastructure/adapters/input/rest/exceptions/`: `exception_handler.py` registers
the domain and request-validation handlers, and `exception_mapper.py` builds
their HTTP problem responses. The application factory only registers them.

A background worker runs in the ASGI process and claims scheduled evaluation
runs from PostgreSQL.

## Local setup

### Prerequisites

- Python 3.12 or later, managed with [uv](https://docs.astral.sh/uv/)
- Docker Compose for the local PostgreSQL instance

### Configure and start PostgreSQL

Create the local configuration from the example. It is preconfigured for the
local Compose database. Replace the OIDC and provider placeholders before
making authenticated requests or executing an evaluation.

```bash
cp .env.example .env
cd resources/compose
docker compose up -d
docker compose ps
cd ../..
```

The Compose package creates a clean database from the ordered SQL scripts in
`resources/compose/postgres/init/`. The application never creates or migrates
tables at runtime. Its connection settings, initialization order, and reset
procedure are documented in
[`resources/compose/README.md`](resources/compose/README.md).

### Install and run the API

```bash
uv sync --extra dev
uv run uvicorn evalscore.main:create_application --factory --host 127.0.0.1 --port 8080
```

The service exposes its command routes under `/v1`. Its interactive OpenAPI
documentation is available at <http://127.0.0.1:8080/docs> and ReDoc at
<http://127.0.0.1:8080/redoc>. Every API request requires a bearer token
accepted by the configured JWT issuer, audience, and JWKS endpoint.

`PROVIDERS_LITELLM_PROFILES`, `PROVIDERS_HTTP_TARGET_PROFILES`, and
`PROVIDERS_AILLM_RUNTIME_PROFILES` are JSON maps. See `.env.example` for their
shape; supply real credentials through the local environment or deployment
secret store.

## Contract and generated server

The generated package in `generated/avh_evalscore_server/` is an implementation
detail of the published OpenAPI contract. Do not edit its generated router or
model files manually. When a new `avh-evalscore` contract release is available,
update the version, tag, artifact checksum in `pyproject.toml`, then run:

```bash
uv run --no-sync contract-sync avh-evalscore
uv run --no-sync generate-source --rest-server --api avh-evalscore-server
uv lock
uv sync --extra dev
```

The handwritten REST controllers and transport/domain mapper belong under
`evalscore/infrastructure/adapters/input/rest/`; they consume the regenerated
API base interfaces.

The pinned toolkit `0.2.0` includes native Pydantic v2 `RootModel` support
for `oneOf` in its `python-fastapi-http` profile. No local toolkit override
or request/response compatibility router is needed. After changing the toolkit
dependency, run `uv sync --locked --extra dev` before generating so the installed
version matches the lockfile.

The generator uses `sourceFolder = "."` to keep the Python package at the
generated project root. Unlike an empty string, this produces valid setuptools
package-discovery paths and avoids an empty `egg_base` during packaging.
Verify the generated package's source distribution and wheel with:

```bash
uv build generated/avh_evalscore_server
```

The pinned contract and generated server are `0.1.2`. The HTTP API accepts
`AILLM_RUNTIME` targets with an explicit `profile` and `model`, as well as the
`ANSWER_RELEVANCY` and `TOXICITY` metrics without `criteria`. `G_EVAL` still
requires criteria. Execution results expose the persisted `judgeTrace`, both
inside a run and through its results endpoint.

## Verification

The project Makefile provides the normal local checks:

```bash
make test
make lint
make verify
```

`make coverage` additionally produces terminal and XML coverage reports. The
unit suite covers domain invariants, use cases, model availability checks,
Opyoid bindings, lazy bootstrap, configuration, session lifecycle, repository
insert/update/read behavior, and the generated-transport boundary.

Mutation testing is available through `make mutation`. It selects only unit
tests and uses at most two worker processes. The development dependencies
include `mutmut` 3.x and pin pytest to 8.x because the current mutation runner
uses a pytest API removed in 9.x. A focused check of model-target serialization,
required-field validation, and HTTP error handlers can be run with:

```bash
uv run mutmut run --max-children 2 \
  'evalscore.infrastructure.adapters.input.rest.evaluation_mapper.*to_evaluation__mutmut_*' \
  'evalscore.infrastructure.adapters.input.rest.evaluation_mapper.*x__required__mutmut_*' \
  'evalscore.infrastructure.adapters.input.rest.exceptions.exception_handler.*' \
  'evalscore.infrastructure.adapters.input.rest.exceptions.exception_mapper.*'
```

Focused mutation results do not represent the whole application's mutation
coverage. Generated mutation workspaces are ignored under `mutants/`.

Database integration tests are opt-in and refuse to run unless the configured
database name ends in `_test`. Create a dedicated local database, then run:

```bash
cd resources/compose
docker compose exec postgres createdb -U postgresqldba evalscore_test
cd ../..
export EVALSCORE_INTEGRATION_DATABASE_URL='postgresql+asyncpg://postgresqldba:admin@localhost:55435/evalscore_test'
make integration
```

The integration fixture creates and removes `avh_evalscore_v1` inside that
dedicated database for each test. Each scenario runs against both SQLAlchemy
metadata and the versioned Compose initialization SQL. It never uses the
development database named `evalscore`. The test database must be exclusive
to this suite; do not run concurrent pytest processes against it.

The integrations cover PostgreSQL constraints, immutable results, atomic
concurrent run claims, and the complete HTTP lifecycle. HTTP tests start the
real ASGI application's lifespan and worker, mount the generated FastAPI
routers, and use real PostgreSQL repositories. They create an evaluation and
trajectory case, execute a run, read results and traces, exercise pagination
and partial updates, and cancel a running case execution. The lifecycle is
verified with HTTP and LiteLLM targets and with AILLM Runtime targets using
each built-in metric; run snapshots and `judgeTrace` are checked after
persistence. Invalid configurations are rejected without creating an
evaluation. JWT validation and
external availability/target/judge adapters are replaced only in the tests;
no LiteLLM, DeepEval, AILLM Runtime, or JWKS service is contacted.

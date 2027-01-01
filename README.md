# Evalscore

Contract-first Python service for authoring and executing reproducible LLM
evaluations. It uses standalone Python libraries and exposes DeepEval `G_EVAL` adapters.

The OpenAPI source is maintained in
[`app-devtools/apis/avh-evalscore/rest`](https://github.com/antoniovho/app-devtools/tree/main/apis/avh-evalscore/rest).
Backend and frontend consume the published **0.9.0** contract.

Start with the [user guide](docs/user-guide.md) for the complete workspace workflow
and real screenshots. See [startup instructions](docs/getting-started.md), the
[60-endpoint API reference](docs/api/index.md) and an
[executable backend walkthrough](docs/backend-walkthrough.md).
Development details live in the [backend](code/README.md) and [frontend](web/README.md)
READMEs; the [plan](docs/plan.md) records implementation phases and validation.

## Local stack

The React frontend lives in [`web/`](web/README.md), in the same repository as the
backend. Run `make web` and open <http://localhost:5173> to author evaluations,
cases and scorecards, import/export JSONL, execute runs and inspect results,
traces and decision evidence. The workspace also includes run history, baselines
and a searchable metric catalog. Experiments compare named variants with
leaderboards and trade-off charts; completed runs can be compared against a
baseline with regression details and policy-gate verdicts.
Prompts have immutable versions and optimizer candidates can be evaluated as an
experiment. Human annotations feed run/evaluation calibration. Imported external
traces can be evaluated against a scorecard without invoking the target.

Docker Compose starts PostgreSQL, applies migrations and serves the API:

```bash
make up
```

The API image installs locked external dependencies from wheels only and builds
the two repository packages separately. A dependency without a compatible wheel
fails the image build instead of running its source build scripts.

For the offline demo, start Ollama and the LiteLLM proxy as well, then seed an
evaluation and wait for its target and judge traces:

```bash
make demo
make seed
```

The seed validates phases 4–9, including imported evidence replay with an unavailable
target. See [trace ingestion and offline evaluation](docs/trace-import.md) for the
phase 9 API, authentication and batch semantics.

The first demo startup downloads the configured Ollama model. CPU-only runs may
take several minutes; the local judge timeout defaults to 900 seconds per attempt
and the seed waits up to 3600 seconds for the run.
To prevent runaway generations on a local CPU, the demo target defaults to 512
output tokens and the judge to 1024 per call. Seed questions request one-sentence
answers to keep structured judging manageable for the small model.
These are demo limits, not changes
to other provider profiles; reaching a limit does not turn a provider error into
a passing result.
Ollama cloud access and LiteLLM telemetry are disabled in this profile.
The API is at
<http://localhost:8080> and its interactive docs are at <http://localhost:8080/docs>.
Host ports bind to `127.0.0.1` by default; local mock authentication and the
development credentials in Compose must not be used outside this stack.

The LiteLLM admin UI is at <http://localhost:4000/ui>: username `admin`,
password `sk-local-demo`. It uses a separate `litellm` database on the existing
PostgreSQL server, created automatically even when the data volume already exists.
LiteLLM applies its own schema migrations at startup; Evalscore tables are unchanged.
For local inspection, new calls store their prompts and responses in LiteLLM spend
logs. Do not send sensitive data to this demo; this content persists in PostgreSQL.

Use `make logs` and `make ps` to inspect the stack, `make down` to stop it, or
`make clean` to also delete its database and model volumes. The backend-only
Python development setup is documented in [`code/README.md`](code/README.md).

## Development

```bash
cd code
uv sync --extra dev
make verify
uv run uvicorn evalscore.main:create_application --factory --reload
```

Root `make verify` checks the backend. Run `pnpm verify` and, after a successful
build, `pnpm test:e2e` inside `web/` for the frontend. PostgreSQL integration tests
require the explicit setup described in the backend README. Browser CI fixtures
do not invoke models; opt-in live demos are listed in the user guide.

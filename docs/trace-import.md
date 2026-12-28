# Imported traces (phase 9)

`POST /v1/traces` accepts either a normalized trace or an array of 1–100 LiteLLM
`generic_api` logging events for **chat completions**. Messages and responses can
be structured JSON or JSON-encoded strings. Other response modalities are rejected.
The request body is limited to 5 MiB; invalid evidence rejects the entire batch.

Events are grouped within each request by `(trace_id or session_id or id, session_id)`
and ordered by start time, end time and event ID. Groups are immutable snapshots:
later batches do not append to an existing group. Use `GET /v1/traces?traceId=...`
and/or `sessionId=...` to locate related snapshots. Pagination uses `offset`/`limit`;
`GET /v1/traces/{id}` returns the stored evidence.

Identical normalized evidence produces the same UUID and retains the original
creation timestamp, including concurrent retries. Changed evidence creates a new
snapshot. Unknown logging metadata is discarded; messages, responses, tool calls,
usage, cost, timestamps and errors are retained. The final step supplies the output;
an empty final output is retained as empty, never replaced with an intermediate answer.

## Authentication and LiteLLM

All endpoints accept the existing bearer authentication. Ingestion additionally
accepts `AUTH_INGESTION_API_KEY` through `AUTH_INGESTION_HEADER` (default:
`X-Evalscore-Ingestion-Key`). This key only authorizes `POST /v1/traces`, not reads
or scheduling runs. Leave the key unset to disable this authentication method.

Configure the LiteLLM `generic_api` callback to send to
`GENERIC_LOGGER_ENDPOINT=http://evalscore:8080/v1/traces` and configure
`GENERIC_LOGGER_HEADERS` with that header and key. Provision secrets through the
deployment environment. Use the actual hostname accessible from LiteLLM.

## Offline evaluation

Create an evaluation with its scorecard and cases, then submit:

```json
{
  "bindings": [
    {"caseId": "<evaluation case UUID>", "traceId": "<imported snapshot UUID>"}
  ]
}
```

to `POST /v1/evaluations/{evaluationId}/trace-runs`. Bindings must contain 1–100
distinct cases belonging to that evaluation. The caller pairs the external input
with the appropriate case and expected output. The response is `202` with the run
location; poll the existing run and results endpoints.

The run snapshots the scorecard, selected cases and imported evidence. It executes
one attempt per case regardless of the evaluation's configured repetitions: replay
does not create independent target samples. Neither target availability nor prompt
resolution nor target invocation is performed. Metrics requiring a judge still call
the configured judge. Failed external executions and missing final textual answers
produce `ERROR` results with their trace preserved. Normal comparisons, gates,
cancellation and reliability endpoints apply to these runs.

Runs expose `executionMode: IMPORTED` and immutable `traceBindings`; ordinary runs
expose `ACTIVE`. The evaluation itself is unchanged.

## Verification and release

`make demo && make seed` includes a synthetic phase 9 batch with one successful
response and one deliberate external failure, then evaluates both using exact-match
and an unavailable target profile. It also checks normalized ingestion, retry
deduplication, filters, provenance and unchanged evaluation repetitions.

The committed bundle is generated from the phase 9 contract branch and pinned by
SHA-256. The release selector intentionally remains `0.8.0` until the contract is
merged and `avh-evalscore-api-v0.9.0` is published. Then update the selector/hash,
run `contract-sync` and `generate-source`, and verify generated parity and tests.
Release the backend after that synchronization and the phase 9 merge, with green
CI and a successful demo. Backend and contract versions are independent: choose
the next backend version from its own published tags, not from the contract number.
At this review the latest published backend tag is `v0.4.0`, while both the package
and application already declare `0.6.0`. Publish `v0.6.0` after the checks above,
unless another backend release lands first; no additional version bump is needed here.

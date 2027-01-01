# Trazas importadas

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## importTraces

**POST `/v1/traces`** — Import traces

Importa de forma atómica evidencia normalizada o un batch de chat completions de LiteLLM. Devuelve snapshots inmutables; retries idénticos reutilizan UUID. No ejecuta proveedores ni añade eventos a snapshots de peticiones anteriores.

**Detalle del contrato:** Atomically imports a normalized trace or a LiteLLM generic_api batch. Events are grouped within the request by trace_id, falling back to session_id and then id. Groups are immutable; later batches create separate snapshots retrievable by traceId/sessionId. Identical normalized evidence is deduplicated. Different content creates a new snapshot. Accepts chat completion events only, with a maximum body size of 5 MiB. Never invokes a provider. Unknown provider metadata and credentials are discarded.

### Entrada

Sin parámetros de ruta ni de consulta.

Cuerpo obligatorio: `application/json`. Modelo: [ImportTracesRequest](schemas.md#importtracesrequest).

Tipo: [NormalizedTraceImport](schemas.md#normalizedtraceimport) / array de [StandardLoggingEvent](schemas.md#standardloggingevent). 


### Salida

HTTP **200** — Operation completed or accepted.

`application/json` · [ImportTracesResponse](schemas.md#importtracesresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [ImportedTrace](schemas.md#importedtrace) |   |


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/traces" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "traceId": "trace-1798666574041",
  "sessionId": "web-w6-1798666574041",
  "output": "READY",
  "trace": {
    "steps": [
      {
        "id": "event-1798666574041",
        "parentId": null,
        "kind": "MODEL",
        "name": "external-demo-model",
        "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
        "output": "READY",
        "truncated": false,
        "status": "OK",
        "error": null,
        "usage": {
          "promptTokens": 3,
          "completionTokens": 1,
          "totalTokens": 4,
          "cachedTokens": 0
        },
        "costUsd": 0.001,
        "ttftMs": null,
        "startedAt": "2026-12-30T21:36:14.041000Z",
        "finishedAt": "2026-12-30T21:36:14.141000Z",
        "metadata": {}
      }
    ]
  }
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "d36b6e24-dd38-5330-95f4-b4fd2271e718",
      "traceId": "trace-1798666574041",
      "sessionId": "web-w6-1798666574041",
      "output": "READY",
      "trace": {
        "steps": [
          {
            "id": "event-1798666574041",
            "parentId": null,
            "kind": "MODEL",
            "name": "external-demo-model",
            "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
            "output": "READY",
            "truncated": false,
            "status": "OK",
            "error": null,
            "usage": {
              "promptTokens": 3,
              "completionTokens": 1,
              "totalTokens": 4,
              "cachedTokens": 0
            },
            "costUsd": 0.001,
            "ttftMs": null,
            "startedAt": "2026-12-30T21:36:14.041000Z",
            "finishedAt": "2026-12-30T21:36:14.141000Z",
            "metadata": {}
          }
        ]
      },
      "createdAt": "2026-12-30T21:36:15.150754Z"
    }
  ]
}
```

## listImportedTraces

**GET `/v1/traces`** — List imported traces

Busca snapshots por traceId externo o sessionId. La respuesta distingue id (UUID persistido) de traceId (etiqueta externa). Varios snapshots pueden compartir etiqueta si cambia el contenido.

**Detalle del contrato:** Lists imported snapshots ordered by creation time and UUID descending.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `traceId` | query | No | string |  maxLength: `255` |
| `sessionId` | query | No | string |  maxLength: `255` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Operation completed or accepted.

`application/json` · [ImportedTraceListResponse](schemas.md#importedtracelistresponse)

Tipo: [ImportTracesResponse](schemas.md#importtracesresponse) + object. 


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/traces?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "d36b6e24-dd38-5330-95f4-b4fd2271e718",
      "traceId": "trace-1798666574041",
      "sessionId": "web-w6-1798666574041",
      "output": "READY",
      "trace": {
        "steps": [
          {
            "id": "event-1798666574041",
            "parentId": null,
            "kind": "MODEL",
            "name": "external-demo-model",
            "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
            "output": "READY",
            "truncated": false,
            "status": "OK",
            "error": null,
            "usage": {
              "promptTokens": 3,
              "completionTokens": 1,
              "totalTokens": 4,
              "cachedTokens": 0
            },
            "costUsd": 0.001,
            "ttftMs": null,
            "startedAt": "2026-12-30T21:36:14.041000Z",
            "finishedAt": "2026-12-30T21:36:14.141000Z",
            "metadata": {}
          }
        ]
      },
      "createdAt": "2026-12-30T21:36:15.150754Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 16
  }
}
```

## getImportedTrace

**GET `/v1/traces/{traceId}`** — Get imported trace

Recupera un snapshot por su UUID persistido, no por el ID externo. Contiene salida final y pasos almacenados; el cliente debe seleccionar el caso correspondiente antes de evaluarlo.

**Detalle del contrato:** Returns complete imported evidence.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `traceId` | path | Sí | string (uuid) |   |

Sin cuerpo de petición.

### Salida

HTTP **200** — Operation completed or accepted.

`application/json` · [ImportedTrace](schemas.md#importedtrace)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | string (uuid) |   |
| `traceId` | Sí | string |   |
| `sessionId` | No | string |  admite null |
| `output` | Sí | string |   |
| `trace` | Sí | [EvaluationTrace](schemas.md#evaluationtrace) |   |
| `createdAt` | Sí | string (date-time) |   |


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/traces/d36b6e24-dd38-5330-95f4-b4fd2271e718" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "d36b6e24-dd38-5330-95f4-b4fd2271e718",
  "traceId": "trace-1798666574041",
  "sessionId": "web-w6-1798666574041",
  "output": "READY",
  "trace": {
    "steps": [
      {
        "id": "event-1798666574041",
        "parentId": null,
        "kind": "MODEL",
        "name": "external-demo-model",
        "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
        "output": "READY",
        "truncated": false,
        "status": "OK",
        "error": null,
        "usage": {
          "promptTokens": 3,
          "completionTokens": 1,
          "totalTokens": 4,
          "cachedTokens": 0
        },
        "costUsd": 0.001,
        "ttftMs": null,
        "startedAt": "2026-12-30T21:36:14.041000Z",
        "finishedAt": "2026-12-30T21:36:14.141000Z",
        "metadata": {}
      }
    ]
  },
  "createdAt": "2026-12-30T21:36:15.150754Z"
}
```

## scheduleTraceRun

**POST `/v1/evaluations/{evaluationId}/trace-runs`** — Schedule trace run

Asocia entre 1 y 100 casos distintos de la suite a UUID de snapshots. Crea run IMPORTED con un intento por caso; no verifica ni llama al target, aunque métricas con juez sí pueden llamarlo. Evidencia fallida o sin texto final genera ERROR, no un fallo de calidad.

**Detalle del contrato:** Pins selected cases and imported evidence with the current scorecard. Each case must belong to this evaluation and appear once. Runs exactly one attempt per binding regardless of evaluation repetitions. Uses existing run lifecycle, results and cancellation. Never checks or invokes the target or resolves its prompt; judge access remains necessary for judge-based metrics. Failed external executions and empty final textual responses produce ERROR results with evidence retained. Returns 404 for missing cases or traces and 422 for invalid bindings.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | string (uuid) |   |

Cuerpo obligatorio: `application/json`. Modelo: [ScheduleTraceRunRequest](schemas.md#scheduletracerunrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `bindings` | Sí | array de [TraceCaseBinding](schemas.md#tracecasebinding) |  minItems: `1`; maxItems: `100` |

No admite campos adicionales.


### Salida

HTTP **202** — Run scheduled.

`application/json` · [EvaluationRun](schemas.md#evaluationrun)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `status` | Sí | [EvaluationRunStatus](schemas.md#evaluationrunstatus) | Lifecycle state of an asynchronous evaluation run. COMPLETED means every attempt was processed, although some attempts may have an ERROR status. FAILED is reserved for run-level failures, such as unavailable configuration or infrastructure errors. enum: `["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]` |
| `snapshot` | Sí | [Evaluation](schemas.md#evaluation) |   |
| `promptSnapshot` | No | [PromptSnapshot](schemas.md#promptsnapshot) | Prompt version resolved when the run was scheduled. messages is present for LOCAL prompts; template holds the raw LITELLM template when the gateway exposes it.  |
| `executionMode` | No | string | IMPORTED evaluates pinned external evidence without executing the target. enum: `["ACTIVE", "IMPORTED"]`; default: `"ACTIVE"` |
| `traceBindings` | No | array de [TraceCaseBinding](schemas.md#tracecasebinding) |   |
| `createdAt` | Sí | string (date-time) |   |
| `startedAt` | No | string (date-time) |   |
| `finishedAt` | No | string (date-time) |   |
| `error` | No | string |  maxLength: `5000` |
| `summary` | No | [EvaluationRunSummary](schemas.md#evaluationrunsummary) | Outcome counts of the result attempts persisted for a run.  |
| `results` | No | array de [EvaluationResult](schemas.md#evaluationresult) | Persisted result attempts available when the run is retrieved.  |

No admite campos adicionales.


Cabecera `Location`: URL of the scheduled evaluation run.

Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/trace-runs" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "bindings": [
    {
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "traceId": "d36b6e24-dd38-5330-95f4-b4fd2271e718"
    }
  ]
}
JSON
```

Respuesta ilustrativa HTTP 202:

```json
{
  "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "status": "CREATED",
  "snapshot": {
    "id": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
    "name": "Web trace smoke 1798666574041",
    "description": null,
    "target": {
      "kind": "HTTP",
      "profile": "unavailable-offline"
    },
    "scorecard": {
      "metrics": [
        {
          "id": "exact",
          "kind": "EXACT_MATCH",
          "threshold": 1.0,
          "weight": 1.0,
          "params": {}
        }
      ]
    },
    "repetitions": 1,
    "concurrency": 1,
    "createdAt": "2026-12-30T21:36:16.006966Z",
    "updatedAt": "2026-12-30T21:36:16.006966Z"
  },
  "executionMode": "IMPORTED",
  "createdAt": "2026-12-30T21:36:16.951049Z",
  "traceBindings": [
    {
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "traceId": "d36b6e24-dd38-5330-95f4-b4fd2271e718"
    }
  ]
}
```

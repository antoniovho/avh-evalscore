# Ejecuciones y resultados

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listEvaluationCaseRuns

**GET `/v1/evaluations/{evaluationId}/cases/{caseId}/runs`** — List evaluation case runs

Consulta los runs asociados al caso, con filtros de estado y fechas. No dispara ejecuciones nuevas; para intentos y métricas de un run usa su listado de resultados.

**Detalle del contrato:** Returns a paginated history of runs whose immutable snapshot contains the case.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `caseId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation case.  |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [EvaluationRunSortBy](schemas.md#evaluationrunsortby) | Field used to order evaluation runs. enum: `["CREATED_AT", "STARTED_AT", "FINISHED_AT", "STATUS"]`; default: `"CREATED_AT"` |
| `status` | query | No | [EvaluationRunStatus](schemas.md#evaluationrunstatus) | Return only runs in this lifecycle state. enum: `["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation case runs

`application/json` · [EvaluationRunListResponse](schemas.md#evaluationrunlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [EvaluationRun](schemas.md#evaluationrun) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases/221f6101-eba2-4d46-9c91-cc180fa4d44f/runs?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
      "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
      "status": "COMPLETED",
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
      "traceBindings": [
        {
          "caseId": "73a4acb6-a5f3-4000-ab44-6e68b078a59a",
          "traceId": "d36b6e24-dd38-5330-95f4-b4fd2271e718"
        },
        {
          "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
          "traceId": "be7e8a6c-0668-5d84-b63d-abb9c0b7c5c7"
        }
      ],
      "createdAt": "2026-12-30T21:36:16.951049Z",
      "startedAt": "2026-12-30T21:36:17.766137Z",
      "finishedAt": "2026-12-30T21:36:17.858902Z",
      "summary": {
        "total": 2,
        "passed": 1,
        "failed": 0,
        "errored": 1
      },
      "results": []
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 1
  }
}
```

## scheduleEvaluationCaseRun

**POST `/v1/evaluations/{evaluationId}/cases/{caseId}/runs`** — Schedule one evaluation case

Programa solo el caso indicado con la configuración de su suite. El 202 devuelve el run creado; consulta su id hasta estado terminal y después sus resultados. No envíes una definición de caso en el cuerpo.

**Detalle del contrato:** Captures the current evaluation configuration and the requested owned case, then schedules its asynchronous execution. The resulting run contains a single immutable case snapshot.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `caseId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation case.  |

Sin cuerpo de petición.

### Salida

HTTP **202** — Evaluation case run accepted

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


Cabecera `Location`: URI del recurso creado.

Errores declarados: 401, 404, 422, 500, 502. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases/221f6101-eba2-4d46-9c91-cc180fa4d44f/runs" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 202:

```json
{
  "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "status": "CREATED",
  "snapshot": {
    "id": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
    "name": "Guía: saludo",
    "description": null,
    "target": {
      "kind": "LITELLM",
      "profile": "local-gateway",
      "model": "local-model",
      "parameters": {
        "temperature": 0,
        "maxTokens": 32
      }
    },
    "scorecard": {
      "metrics": [
        {
          "id": "exact",
          "kind": "EXACT_MATCH",
          "threshold": 1,
          "weight": 1,
          "params": {}
        }
      ]
    },
    "repetitions": 1,
    "concurrency": 1,
    "createdAt": "2026-12-30T21:36:16.006966Z",
    "updatedAt": "2026-12-30T21:36:16.006966Z"
  },
  "executionMode": "ACTIVE",
  "createdAt": "2026-12-30T21:36:16.951049Z"
}
```

## listEvaluationRuns

**GET `/v1/evaluations/{evaluationId}/runs`** — List evaluation runs

Historial paginado de una suite. Cada entrada identifica su estado y snapshot; los filtros permiten seleccionar, por ejemplo, runs completados. Un listado vacío es distinto de una suite inexistente.

**Detalle del contrato:** Returns a paginated list of historical and active runs for an evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [EvaluationRunSortBy](schemas.md#evaluationrunsortby) | Field used to order evaluation runs. enum: `["CREATED_AT", "STARTED_AT", "FINISHED_AT", "STATUS"]`; default: `"CREATED_AT"` |
| `status` | query | No | [EvaluationRunStatus](schemas.md#evaluationrunstatus) | Return only runs in this lifecycle state. enum: `["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation runs

`application/json` · [EvaluationRunListResponse](schemas.md#evaluationrunlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [EvaluationRun](schemas.md#evaluationrun) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/runs?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
      "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
      "status": "COMPLETED",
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
      "traceBindings": [
        {
          "caseId": "73a4acb6-a5f3-4000-ab44-6e68b078a59a",
          "traceId": "d36b6e24-dd38-5330-95f4-b4fd2271e718"
        },
        {
          "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
          "traceId": "be7e8a6c-0668-5d84-b63d-abb9c0b7c5c7"
        }
      ],
      "createdAt": "2026-12-30T21:36:16.951049Z",
      "startedAt": "2026-12-30T21:36:17.766137Z",
      "finishedAt": "2026-12-30T21:36:17.858902Z",
      "summary": {
        "total": 2,
        "passed": 1,
        "failed": 0,
        "errored": 1
      },
      "results": []
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 1
  }
}
```

## scheduleEvaluationRun

**POST `/v1/evaluations/{evaluationId}/runs`** — Schedule an evaluation run

Programa los casos de la suite con su configuración y prompt resuelto. El cuerpo es opcional; sus opciones están descritas abajo. El 202 confirma la programación, no la calidad: consulta después el run y sus intentos.

**Detalle del contrato:** Captures the current evaluation definition and schedules it for asynchronous processing. An optional promptRef overrides the prompt only in this run's snapshot and is resolved and pinned before scheduling. The evaluation is never modified. The override requires a LITELLM target (422 otherwise); unknown LOCAL prompts/versions or missing template variables return 422 and provider failures return 502. Without an override, existing bodyless scheduling is unchanged.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo opcional: `application/json`. Modelo: [ScheduleEvaluationRunRequest](schemas.md#scheduleevaluationrunrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `promptRef` | No | [PromptRef](schemas.md#promptref) | Prompt applied by a LITELLM target. Without version, the latest version is resolved and pinned in the run promptSnapshot when the run is scheduled. LOCAL prompts are rendered by Evalscore with the case variables and their messages are sent before the case messages; every template variable must exist in the variables of each scheduled case. LITELLM prompts are applied by the gateway with the pinned version and the case variables.  |


### Salida

HTTP **202** — Evaluation run accepted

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


Cabecera `Location`: URI del recurso creado.

Errores declarados: 401, 404, 422, 500, 502. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/runs" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{}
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
    "name": "Guía: saludo",
    "description": null,
    "target": {
      "kind": "LITELLM",
      "profile": "local-gateway",
      "model": "local-model",
      "parameters": {
        "temperature": 0,
        "maxTokens": 32
      }
    },
    "scorecard": {
      "metrics": [
        {
          "id": "exact",
          "kind": "EXACT_MATCH",
          "threshold": 1,
          "weight": 1,
          "params": {}
        }
      ]
    },
    "repetitions": 1,
    "concurrency": 1,
    "createdAt": "2026-12-30T21:36:16.006966Z",
    "updatedAt": "2026-12-30T21:36:16.006966Z"
  },
  "executionMode": "ACTIVE",
  "createdAt": "2026-12-30T21:36:16.951049Z"
}
```

## getEvaluationRun

**GET `/v1/evaluation-runs/{runId}`** — Get an evaluation run

Obtiene estado, configuración inmutable, summary y resultados persistidos disponibles. COMPLETED puede incluir ERROR en intentos. IMPORTED señala que se puntuó evidencia externa sin ejecutar target; traceBindings conserva la procedencia.

**Detalle del contrato:** Returns the status, immutable configuration snapshot, and failure detail of one run.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation run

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


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "status": "COMPLETED",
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
  "traceBindings": [
    {
      "caseId": "73a4acb6-a5f3-4000-ab44-6e68b078a59a",
      "traceId": "d36b6e24-dd38-5330-95f4-b4fd2271e718"
    },
    {
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "traceId": "be7e8a6c-0668-5d84-b63d-abb9c0b7c5c7"
    }
  ],
  "createdAt": "2026-12-30T21:36:16.951049Z",
  "startedAt": "2026-12-30T21:36:17.766137Z",
  "finishedAt": "2026-12-30T21:36:17.858902Z",
  "summary": {
    "total": 2,
    "passed": 1,
    "failed": 0,
    "errored": 1
  },
  "results": [
    {
      "id": "1fa2557f-95bc-449c-8c29-c4aa062bf8b4",
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "attempt": 1,
      "status": "ERROR",
      "output": null,
      "outputTruncated": false,
      "score": null,
      "passed": null,
      "reasoning": null,
      "metricScores": [
        {
          "metricId": "exact",
          "kind": "EXACT_MATCH",
          "status": "ERROR",
          "score": null,
          "passed": null,
          "reasoning": null,
          "judgeCostUsd": null,
          "errorCode": "TARGET_INVOCATION_ERROR",
          "errorMessage": "TargetInvocationError: imported target execution failed"
        }
      ],
      "errorCode": "TARGET_INVOCATION_ERROR",
      "errorMessage": "TargetInvocationError: imported target execution failed",
      "trace": {
        "steps": [
          {
            "id": "event-1798666574041-failed",
            "parentId": null,
            "kind": "MODEL",
            "name": "external-demo-model",
            "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
            "output": null,
            "truncated": false,
            "status": "ERROR",
            "error": "Synthetic external provider failure",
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
      "efficiency": {
        "modelCalls": 1,
        "toolCalls": 0,
        "redundantToolCalls": 0,
        "loopsDetected": 0,
        "totalTokens": 4,
        "costUsd": 0.001,
        "latencyMs": 100,
        "ttftMs": null
      },
      "usage": {
        "target": {
          "modelCalls": 1,
          "promptTokens": 3,
          "completionTokens": 1,
          "totalTokens": 4,
          "cachedTokens": 0,
          "costUsd": 0.001
        },
        "judge": {
          "modelCalls": 0,
          "promptTokens": 0,
          "completionTokens": 0,
          "totalTokens": 0,
          "cachedTokens": 0,
          "costUsd": null
        }
      },
      "createdAt": "2026-12-30T21:36:17.833404Z"
    },
    {
      "id": "978ba46d-ac06-40fe-88c7-a2aacec7377d",
      "caseId": "73a4acb6-a5f3-4000-ab44-6e68b078a59a",
      "attempt": 1,
      "status": "PASSED",
      "output": "READY",
      "outputTruncated": false,
      "score": 1.0,
      "passed": true,
      "reasoning": "All configured metrics met their thresholds.",
      "metricScores": [
        {
          "metricId": "exact",
          "kind": "EXACT_MATCH",
          "status": "PASSED",
          "score": 1.0,
          "passed": true,
          "reasoning": "The actual and expected outputs are exact matches.",
          "judgeCostUsd": null,
          "errorCode": null,
          "errorMessage": null
        }
      ],
      "errorCode": null,
      "errorMessage": null,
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
      "efficiency": {
        "modelCalls": 1,
        "toolCalls": 0,
        "redundantToolCalls": 0,
        "loopsDetected": 0,
        "totalTokens": 4,
        "costUsd": 0.001,
        "latencyMs": 100,
        "ttftMs": null
      },
      "usage": {
        "target": {
          "modelCalls": 1,
          "promptTokens": 3,
          "completionTokens": 1,
          "totalTokens": 4,
          "cachedTokens": 0,
          "costUsd": 0.001
        },
        "judge": {
          "modelCalls": 0,
          "promptTokens": 0,
          "completionTokens": 0,
          "totalTokens": 0,
          "cachedTokens": 0,
          "costUsd": null
        }
      },
      "createdAt": "2026-12-30T21:36:17.825735Z"
    }
  ]
}
```

## listEvaluationRunResults

**GET `/v1/evaluation-runs/{runId}/results`** — List immutable evaluation results

Lista intentos inmutables con filtros de estado, caso, score y orden cuando se declaran abajo. Un caso puede aparecer varias veces por sus repeticiones. output y trazas pueden ser previews; usa el endpoint trace para el contenido persistido completo.

**Detalle del contrato:** Returns a paginated list of result attempts produced by the requested run.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [EvaluationResultSortBy](schemas.md#evaluationresultsortby) | Field used to order evaluation results. enum: `["CREATED_AT", "SCORE", "ATTEMPT"]`; default: `"CREATED_AT"` |
| `passed` | query | No | [EvaluationResultPassedFilter](schemas.md#evaluationresultpassedfilter) | Return attempts where all metrics and trajectory constraints passed or failed.  |
| `status` | query | No | [EvaluationResultStatus](schemas.md#evaluationresultstatus) | Return only result attempts with this outcome. enum: `["PASSED", "FAILED", "ERROR"]` |
| `caseId` | query | No | [UUID](schemas.md#uuid) | Return only result attempts for this evaluation case.  |
| `minScore` | query | No | [EvaluationResultScore](schemas.md#evaluationresultscore) | Inclusive lower bound for the informational weighted aggregate score. minimum: `0`; maximum: `1` |
| `maxScore` | query | No | [EvaluationResultScore](schemas.md#evaluationresultscore) | Inclusive upper bound for the informational weighted aggregate score. minimum: `0`; maximum: `1` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation results

`application/json` · [EvaluationResultListResponse](schemas.md#evaluationresultlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [EvaluationResult](schemas.md#evaluationresult) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/results?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "1fa2557f-95bc-449c-8c29-c4aa062bf8b4",
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "attempt": 1,
      "status": "ERROR",
      "output": null,
      "outputTruncated": false,
      "score": null,
      "passed": null,
      "reasoning": null,
      "metricScores": [
        {
          "metricId": "exact",
          "kind": "EXACT_MATCH",
          "status": "ERROR",
          "score": null,
          "passed": null,
          "reasoning": null,
          "judgeCostUsd": null,
          "errorCode": "TARGET_INVOCATION_ERROR",
          "errorMessage": "TargetInvocationError: imported target execution failed"
        }
      ],
      "errorCode": "TARGET_INVOCATION_ERROR",
      "errorMessage": "TargetInvocationError: imported target execution failed",
      "trace": {
        "steps": [
          {
            "id": "event-1798666574041-failed",
            "parentId": null,
            "kind": "MODEL",
            "name": "external-demo-model",
            "input": "[{\"content\": \"Ready?\", \"role\": \"user\"}]",
            "output": null,
            "truncated": false,
            "status": "ERROR",
            "error": "Synthetic external provider failure",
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
      "efficiency": {
        "modelCalls": 1,
        "toolCalls": 0,
        "redundantToolCalls": 0,
        "loopsDetected": 0,
        "totalTokens": 4,
        "costUsd": 0.001,
        "latencyMs": 100,
        "ttftMs": null
      },
      "usage": {
        "target": {
          "modelCalls": 1,
          "promptTokens": 3,
          "completionTokens": 1,
          "totalTokens": 4,
          "cachedTokens": 0,
          "costUsd": 0.001
        },
        "judge": {
          "modelCalls": 0,
          "promptTokens": 0,
          "completionTokens": 0,
          "totalTokens": 0,
          "cachedTokens": 0,
          "costUsd": null
        }
      },
      "createdAt": "2026-12-30T21:36:17.833404Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 2
  }
}
```

## getEvaluationRunResultTrace

**GET `/v1/evaluation-runs/{runId}/results/{resultId}/trace`** — Get the complete trace of a result attempt

Devuelve salida y trazas completas persistidas del intento, incluidas las del juez cuando existen. truncated sigue siendo relevante: el límite de almacenamiento no puede deshacerse con esta lectura.

**Detalle del contrato:** Returns the complete persisted output, target trace, and judge traces produced for each metric of one result attempt. Listings only return previews of this content.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `resultId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation result attempt.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Complete result trace

`application/json` · [EvaluationResultTrace](schemas.md#evaluationresulttrace)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `resultId` | Sí | [UUID](schemas.md#uuid) |   |
| `output` | No | string |  admite null |
| `outputTruncated` | Sí | boolean | Whether output was shortened by the service storage safety limit.  |
| `trace` | No | [EvaluationTrace](schemas.md#evaluationtrace) |   |
| `metricTraces` | No | array de [EvaluationMetricTrace](schemas.md#evaluationmetrictrace) |  maxItems: `100` |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/results/978ba46d-ac06-40fe-88c7-a2aacec7377d/trace" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "resultId": "978ba46d-ac06-40fe-88c7-a2aacec7377d",
  "output": "READY",
  "outputTruncated": false,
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
```

## cancelEvaluationRun

**POST `/v1/evaluation-runs/{runId}/cancellations`** — Cancel an evaluation run

Solicita cancelar un run activo. Los intentos ya persistidos permanecen. Un estado terminal produce 409; no es una operación DELETE ni un mecanismo para limpiar el historial.

**Detalle del contrato:** Requests cancellation of a run that has not reached a terminal state.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation run cancelled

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


Errores declarados: 401, 404, 409, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/cancellations" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "status": "CANCELLED",
  "snapshot": {
    "id": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
    "name": "Guía: saludo",
    "description": null,
    "target": {
      "kind": "LITELLM",
      "profile": "local-gateway",
      "model": "local-model",
      "parameters": {
        "temperature": 0,
        "maxTokens": 32
      }
    },
    "scorecard": {
      "metrics": [
        {
          "id": "exact",
          "kind": "EXACT_MATCH",
          "threshold": 1,
          "weight": 1,
          "params": {}
        }
      ]
    },
    "repetitions": 1,
    "concurrency": 1,
    "createdAt": "2026-12-30T21:36:16.006966Z",
    "updatedAt": "2026-12-30T21:36:16.006966Z"
  },
  "executionMode": "ACTIVE",
  "createdAt": "2026-12-30T21:36:16.951049Z",
  "finishedAt": "2026-12-31T10:00:00Z"
}
```

# Evaluaciones y casos

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listEvaluations

**GET `/v1/evaluations`** — List evaluations

Busca definiciones del usuario con filtros de nombre o tipo de target. data contiene solo la página solicitada y pagination.total el total filtrado; no contiene casos ni resultados de cada suite.

**Detalle del contrato:** Returns a paginated list of evaluation definitions available for execution.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [EvaluationSortBy](schemas.md#evaluationsortby) | Field used to order evaluation suites. enum: `["NAME", "CREATED_AT", "UPDATED_AT"]`; default: `"CREATED_AT"` |
| `name` | query | No | [EvaluationNameFilter](schemas.md#evaluationnamefilter) | Case-insensitive partial match on the evaluation name. minLength: `1`; maxLength: `255` |
| `targetKind` | query | No | [TargetKind](schemas.md#targetkind) | Return only evaluations with this target kind. enum: `["LITELLM", "HTTP", "AILLM_RUNTIME"]` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluations

`application/json` · [EvaluationListResponse](schemas.md#evaluationlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [Evaluation](schemas.md#evaluation) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "0567d696-faf6-424c-b2c1-6050fdf80df3",
      "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
      "description": null,
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0,
          "maxTokens": 64
        },
        "maxAgentTurns": 5,
        "prompt": {
          "source": "LOCAL",
          "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
          "version": 2
        }
      },
      "scorecard": {
        "judge": {
          "profile": "local-judge",
          "model": "qwen2.5:1.5b"
        },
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
      "createdAt": "2026-12-30T21:38:20.608003Z",
      "updatedAt": "2026-12-30T21:38:20.608003Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 45
  }
}
```

## createEvaluation

**POST `/v1/evaluations`** — Create an evaluation

Crea la definición, no la ejecuta. target referencia perfiles del servidor; scorecard declara IDs de métricas únicos, parámetros, umbrales, pesos y juez cuando sea necesario. La respuesta añade UUID, fechas y valores por defecto.

**Detalle del contrato:** Creates an evaluation definition with a configured target and evaluation engine.

### Entrada

Sin parámetros de ruta ni de consulta.

Cuerpo obligatorio: `application/json`. Modelo: [CreateEvaluationRequest](schemas.md#createevaluationrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `target` | Sí | [TargetConfiguration](schemas.md#targetconfiguration) |   |
| `scorecard` | Sí | [Scorecard](schemas.md#scorecard) | Optional judge configuration and 1 to 100 metrics applied to each evaluation case. The judge is required when any metric has requiresJudge true in the metric catalog; otherwise the request is rejected with 422. Scorecards with only deterministic metrics may omit it.  |
| `repetitions` | No | integer |  default: `1`; minimum: `1`; maximum: `100` |
| `concurrency` | No | integer |  default: `1`; minimum: `1`; maximum: `20` |

No admite campos adicionales.


### Salida

HTTP **201** — Evaluation created

`application/json` · [Evaluation](schemas.md#evaluation)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `target` | Sí | [TargetConfiguration](schemas.md#targetconfiguration) |   |
| `scorecard` | Sí | [Scorecard](schemas.md#scorecard) | Optional judge configuration and 1 to 100 metrics applied to each evaluation case. The judge is required when any metric has requiresJudge true in the metric catalog; otherwise the request is rejected with 422. Scorecards with only deterministic metrics may omit it.  |
| `repetitions` | Sí | integer |  minimum: `1`; maximum: `100` |
| `concurrency` | Sí | integer |  minimum: `1`; maximum: `20` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "name": "Guía: saludo",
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
  "concurrency": 1
}
JSON
```

Respuesta ilustrativa HTTP 201:

```json
{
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
}
```

## getEvaluation

**GET `/v1/evaluations/{evaluationId}`** — Get an evaluation

Lee la definición actual. Para saber con qué configuración se produjo un resultado, consulta el snapshot de su run, no esta definición mutable. Los casos se recuperan con su propio endpoint.

**Detalle del contrato:** Returns the current configuration of the requested evaluation definition.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation

`application/json` · [Evaluation](schemas.md#evaluation)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `target` | Sí | [TargetConfiguration](schemas.md#targetconfiguration) |   |
| `scorecard` | Sí | [Scorecard](schemas.md#scorecard) | Optional judge configuration and 1 to 100 metrics applied to each evaluation case. The judge is required when any metric has requiresJudge true in the metric catalog; otherwise the request is rejected with 422. Scorecards with only deterministic metrics may omit it.  |
| `repetitions` | Sí | integer |  minimum: `1`; maximum: `100` |
| `concurrency` | Sí | integer |  minimum: `1`; maximum: `20` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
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
  "repetitions": 3,
  "concurrency": 1,
  "createdAt": "2026-12-30T21:36:16.006966Z",
  "updatedAt": "2026-12-30T21:36:16.006966Z"
}
```

## updateEvaluation

**PATCH `/v1/evaluations/{evaluationId}`** — Update an evaluation

Modifica los campos enviados de la definición. Suministra completa la configuración anidada que cambias, como scorecard o target. La respuesta devuelve la definición resultante; no reevalúa ni reescribe runs existentes.

**Detalle del contrato:** Applies a partial update to an evaluation definition without changing its identity.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo obligatorio: `application/json`. Modelo: [UpdateEvaluationRequest](schemas.md#updateevaluationrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | No | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `target` | No | [TargetConfiguration](schemas.md#targetconfiguration) |   |
| `scorecard` | No | [Scorecard](schemas.md#scorecard) | Optional judge configuration and 1 to 100 metrics applied to each evaluation case. The judge is required when any metric has requiresJudge true in the metric catalog; otherwise the request is rejected with 422. Scorecards with only deterministic metrics may omit it.  |
| `repetitions` | No | integer |  minimum: `1`; maximum: `100` |
| `concurrency` | No | integer |  minimum: `1`; maximum: `20` |

No admite campos adicionales.


### Salida

HTTP **200** — Evaluation updated

`application/json` · [Evaluation](schemas.md#evaluation)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `target` | Sí | [TargetConfiguration](schemas.md#targetconfiguration) |   |
| `scorecard` | Sí | [Scorecard](schemas.md#scorecard) | Optional judge configuration and 1 to 100 metrics applied to each evaluation case. The judge is required when any metric has requiresJudge true in the metric catalog; otherwise the request is rejected with 422. Scorecards with only deterministic metrics may omit it.  |
| `repetitions` | Sí | integer |  minimum: `1`; maximum: `100` |
| `concurrency` | Sí | integer |  minimum: `1`; maximum: `20` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PATCH "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "name": "Guía: saludo revisado"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "name": "Guía: saludo revisado",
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
}
```

## listEvaluationCases

**GET `/v1/evaluations/{evaluationId}/cases`** — List evaluation cases

Lista casos de la suite, discriminados por kind. Los filtros y sortBy se aplican antes de paginar. Los casos pueden incluir referencias, variables, contexto y herramientas esperadas según su tipo.

**Detalle del contrato:** Returns a paginated list of cases belonging to the requested evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [EvaluationCaseSortBy](schemas.md#evaluationcasesortby) | Field used to order evaluation cases. enum: `["CREATED_AT", "UPDATED_AT"]`; default: `"CREATED_AT"` |
| `kind` | query | No | [EvaluationCaseKind](schemas.md#evaluationcasekind) | Return only cases of this kind. enum: `["SINGLE_TURN", "MULTI_TURN", "TRAJECTORY"]` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation cases

`application/json` · [EvaluationCaseListResponse](schemas.md#evaluationcaselistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [EvaluationCase](schemas.md#evaluationcase) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "kind": "SINGLE_TURN",
      "input": "Ready?",
      "expectedOutput": "READY",
      "createdAt": "2026-12-30T21:36:16.149867Z",
      "updatedAt": "2026-12-30T21:36:16.149867Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 2
  }
}
```

## createEvaluationCase

**POST `/v1/evaluations/{evaluationId}/cases`** — Create an evaluation case

Añade un caso. SINGLE_TURN usa input, MULTI_TURN mensajes, TRAJECTORY input y expectativas de pasos. expectedOutput y otros campos deben satisfacer los requisitos de las métricas para que la ejecución pueda evaluarse.

**Detalle del contrato:** Adds a single-turn, multi-turn, or trajectory case to an evaluation definition.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo obligatorio: `application/json`. Modelo: [CreateEvaluationCaseRequest](schemas.md#createevaluationcaserequest).

Tipo: [CreateSingleTurnEvaluationCaseRequest](schemas.md#createsingleturnevaluationcaserequest) / [CreateMultiTurnEvaluationCaseRequest](schemas.md#createmultiturnevaluationcaserequest) / [CreateTrajectoryEvaluationCaseRequest](schemas.md#createtrajectoryevaluationcaserequest). 


### Salida

HTTP **201** — Evaluation case created

`application/json` · [EvaluationCase](schemas.md#evaluationcase)

Tipo: [SingleTurnEvaluationCase](schemas.md#singleturnevaluationcase) / [MultiTurnEvaluationCase](schemas.md#multiturnevaluationcase) / [TrajectoryEvaluationCase](schemas.md#trajectoryevaluationcase). 


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "kind": "SINGLE_TURN",
  "input": "Reply exactly READY.",
  "expectedOutput": "READY"
}
JSON
```

Respuesta ilustrativa HTTP 201:

```json
{
  "id": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
  "kind": "SINGLE_TURN",
  "input": "Reply exactly READY.",
  "expectedOutput": "READY",
  "createdAt": "2026-12-30T21:36:16.149867Z",
  "updatedAt": "2026-12-30T21:36:16.149867Z"
}
```

## importEvaluationCases

**POST `/v1/evaluations/{evaluationId}/cases:import`** — Import evaluation cases

Envía JSONL como texto, no un array JSON. Cada línea describe un caso nuevo, sin UUID ni fechas. El batch es atómico y añade registros; importedCount indica cuántos se crearon. Reimportar no actualiza ni deduplica casos.

**Detalle del contrato:** Atomically appends cases from a JSON Lines document. The document may be at most 5 MiB and contain at most 1,000 records. Each non-empty line must be one case object accepted by the evaluation case create schema. If any record is invalid, no cases are added and the response identifies invalid line numbers.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo obligatorio: `application/x-ndjson`. Modelo: string (binary).

Tipo: string (binary). 


### Salida

HTTP **200** — All cases were imported atomically.

`application/json` · [EvaluationCaseImportResponse](schemas.md#evaluationcaseimportresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `importedCount` | Sí | integer |  minimum: `0`; maximum: `1000` |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 413, 415, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases:import" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/x-ndjson' --data-binary @- <<'JSON'
{"kind": "SINGLE_TURN", "input": "Reply exactly READY.", "expectedOutput": "READY"}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "importedCount": 1
}
```

## exportEvaluationCases

**GET `/v1/evaluations/{evaluationId}/cases:export`** — Export evaluation cases

Descarga un documento JSONL con todas las definiciones de caso de la suite, sin campos generados. Puedes guardarlo con curl -o cases.jsonl y enviarlo después como cuerpo de importación; no lo deserialices como un único JSON.

**Detalle del contrato:** Returns all cases belonging to the evaluation as a JSON Lines document, with one create-request-shaped case object per line and no pagination. Server-generated id and timestamp fields are omitted, so the exported records can be imported again; a re-import creates new case identifiers. Exports of more than 1,000 cases or 5 MiB must be split into several documents to respect the import limits.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation cases in JSON Lines format.

`application/x-ndjson` · string (binary)

Tipo: string (binary). 


Errores declarados: 401, 404, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases:export" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```text
{"kind": "SINGLE_TURN", "input": "Reply exactly READY.", "expectedOutput": "READY"}
```

## getEvaluationCase

**GET `/v1/evaluations/{evaluationId}/cases/{caseId}`** — Get an evaluation case

Obtiene la definición actual de un caso perteneciente a la suite indicada. Esta referencia puede diferir de la que se fijó al programar un run histórico.

**Detalle del contrato:** Returns one case from the requested evaluation definition.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `caseId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation case.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation case

`application/json` · [EvaluationCase](schemas.md#evaluationcase)

Tipo: [SingleTurnEvaluationCase](schemas.md#singleturnevaluationcase) / [MultiTurnEvaluationCase](schemas.md#multiturnevaluationcase) / [TrajectoryEvaluationCase](schemas.md#trajectoryevaluationcase). 


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases/221f6101-eba2-4d46-9c91-cc180fa4d44f" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
  "kind": "SINGLE_TURN",
  "input": "Ready?",
  "expectedOutput": "READY",
  "createdAt": "2026-12-30T21:36:16.149867Z",
  "updatedAt": "2026-12-30T21:36:16.149867Z"
}
```

## updateEvaluationCase

**PATCH `/v1/evaluations/{evaluationId}/cases/{caseId}`** — Update an evaluation case

Reemplaza la definición editable del caso con un objeto completo del kind seleccionado. Conserva su identidad; los campos omitidos no deben interpretarse como una actualización parcial de cada variante.

**Detalle del contrato:** Replaces the input and expectations of an existing case in an evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |
| `caseId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation case.  |

Cuerpo obligatorio: `application/json`. Modelo: [CreateEvaluationCaseRequest](schemas.md#createevaluationcaserequest).

Tipo: [CreateSingleTurnEvaluationCaseRequest](schemas.md#createsingleturnevaluationcaserequest) / [CreateMultiTurnEvaluationCaseRequest](schemas.md#createmultiturnevaluationcaserequest) / [CreateTrajectoryEvaluationCaseRequest](schemas.md#createtrajectoryevaluationcaserequest). 


### Salida

HTTP **200** — Evaluation case updated

`application/json` · [EvaluationCase](schemas.md#evaluationcase)

Tipo: [SingleTurnEvaluationCase](schemas.md#singleturnevaluationcase) / [MultiTurnEvaluationCase](schemas.md#multiturnevaluationcase) / [TrajectoryEvaluationCase](schemas.md#trajectoryevaluationcase). 


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PATCH "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/cases/221f6101-eba2-4d46-9c91-cc180fa4d44f" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "kind": "SINGLE_TURN",
  "input": "Reply exactly READY.",
  "expectedOutput": "READY"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
  "kind": "SINGLE_TURN",
  "input": "Reply exactly READY.",
  "expectedOutput": "READY",
  "createdAt": "2026-12-30T21:36:16.149867Z",
  "updatedAt": "2026-12-30T21:36:16.149867Z"
}
```

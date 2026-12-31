# Optimización de prompts

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listPromptOptimizations

**GET `/v1/prompt-optimizations`** — List prompt optimizations

Historial paginado de trabajos GEPA. Los filtros permiten localizar jobs por sus recursos relacionados y estado. No inicia una optimización; consulta cada job para candidatos y errores.

**Detalle del contrato:** Returns jobs ordered by creation time and UUID, with offset pagination.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `evaluationId` | query | No | string (uuid) | Filter by evaluation UUID.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — List prompt optimizations

`application/json` · [PromptOptimizationListResponse](schemas.md#promptoptimizationlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [PromptOptimization](schemas.md#promptoptimization) |   |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompt-optimizations?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
      "evaluationId": "0567d696-faf6-424c-b2c1-6050fdf80df3",
      "sourceRunId": "2943c473-d196-461e-8706-76bab0aeeded",
      "status": "COMPLETED",
      "algorithm": "GEPA",
      "metricIds": [
        "exact"
      ],
      "trainingCaseIds": [
        "e9997ab0-abd2-48f5-8100-971bb7724d00",
        "8ade18cb-3a10-4097-8496-b19e054563be",
        "3423669b-305b-4504-946b-31c44ad996a5"
      ],
      "basePromptRef": {
        "source": "LOCAL",
        "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
        "version": 2
      },
      "iterations": 1,
      "maxCandidates": 2,
      "randomSeed": 42,
      "candidates": [
        {
          "promptRef": {
            "source": "LOCAL",
            "promptId": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
            "version": 1
          },
          "changedFromBase": false
        }
      ],
      "createdAt": "2026-12-30T21:38:25.111676Z",
      "updatedAt": "2026-12-30T21:39:09.040052Z",
      "error": null
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 7
  }
}
```

## createPromptOptimization

**POST `/v1/prompt-optimizations`** — Queue prompt optimization

Requiere run COMPLETED con snapshot de prompt LOCAL, juez y al menos dos casos distintos fallidos en las métricas seleccionadas. Omitir metricIds selecciona las disponibles del run; no envíes un array vacío. El 202 devuelve el job pendiente.

**Detalle del contrato:** Queues GEPA using immutable snapshots from a COMPLETED run with a LOCAL prompt and a scorecard judge. At least two distinct cases must have a failed selected metric without metric errors. ERROR-only cases are excluded. Selected metric IDs must exist in the source scorecard. No provider calls occur during the HTTP request. The job has a 30-minute deadline. Candidates preserve template variables and are atomically stored as versions of a new LOCAL prompt with OPTIMIZER origin; existing prompts and evaluations are unchanged. GEPA may retain the base prompt, reported by changedFromBase=false. A failed job publishes no candidates. Credentials and provider error bodies are never exposed. Returns 422 for incompatible source evidence.

### Entrada

Sin parámetros de ruta ni de consulta.

Cuerpo obligatorio: `application/json`. Modelo: [CreatePromptOptimizationRequest](schemas.md#createpromptoptimizationrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `sourceRunId` | Sí | string (uuid) |   |
| `metricIds` | No | array de string |  minItems: `1`; maxItems: `100`; uniqueItems: `true` |
| `iterations` | No | integer |  default: `3`; minimum: `1`; maximum: `10` |
| `maxCandidates` | No | integer |  default: `3`; minimum: `1`; maximum: `5` |
| `randomSeed` | No | integer |  default: `0`; minimum: `0`; maximum: `2147483647` |

No admite campos adicionales.


### Salida

HTTP **202** — Queue prompt optimization

`application/json` · [PromptOptimization](schemas.md#promptoptimization)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | string (uuid) |   |
| `evaluationId` | Sí | string (uuid) |   |
| `sourceRunId` | Sí | string (uuid) |   |
| `status` | Sí | string |  enum: `["PENDING", "RUNNING", "COMPLETED", "FAILED"]` |
| `algorithm` | Sí | string |  enum: `["GEPA"]` |
| `metricIds` | Sí | array de string |   |
| `trainingCaseIds` | Sí | array de string (uuid) |   |
| `basePromptRef` | Sí | [PromptRef](schemas.md#promptref) | Prompt applied by a LITELLM target. Without version, the latest version is resolved and pinned in the run promptSnapshot when the run is scheduled. LOCAL prompts are rendered by Evalscore with the case variables and their messages are sent before the case messages; every template variable must exist in the variables of each scheduled case. LITELLM prompts are applied by the gateway with the pinned version and the case variables.  |
| `iterations` | Sí | integer |  default: `3`; minimum: `1`; maximum: `10` |
| `maxCandidates` | Sí | integer |  default: `3`; minimum: `1`; maximum: `5` |
| `randomSeed` | Sí | integer |  default: `0`; minimum: `0`; maximum: `2147483647` |
| `candidates` | Sí | array de [PromptOptimizationCandidate](schemas.md#promptoptimizationcandidate) |  maxItems: `5` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |
| `error` | No | string |  admite null |

No admite campos adicionales.


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/prompt-optimizations" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "sourceRunId": "2943c473-d196-461e-8706-76bab0aeeded",
  "metricIds": [
    "exact"
  ],
  "iterations": 1,
  "maxCandidates": 2,
  "randomSeed": 0
}
JSON
```

Respuesta ilustrativa HTTP 202:

```json
{
  "id": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
  "evaluationId": "0567d696-faf6-424c-b2c1-6050fdf80df3",
  "sourceRunId": "2943c473-d196-461e-8706-76bab0aeeded",
  "status": "PENDING",
  "algorithm": "GEPA",
  "metricIds": [
    "exact"
  ],
  "trainingCaseIds": [
    "e9997ab0-abd2-48f5-8100-971bb7724d00",
    "8ade18cb-3a10-4097-8496-b19e054563be",
    "3423669b-305b-4504-946b-31c44ad996a5"
  ],
  "basePromptRef": {
    "source": "LOCAL",
    "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
    "version": 2
  },
  "iterations": 1,
  "maxCandidates": 2,
  "randomSeed": 0,
  "candidates": [],
  "createdAt": "2026-12-30T21:38:25.111676Z",
  "updatedAt": "2026-12-30T21:39:09.040052Z",
  "error": null
}
```

## getPromptOptimization

**GET `/v1/prompt-optimizations/{optimizationId}`** — Get prompt optimization

Consulta estado, métricas/casos de entrenamiento, prompt base y candidatos. COMPLETED no garantiza una mejora: changedFromBase false es un resultado válido. FAILED conserva error para diagnóstico.

**Detalle del contrato:** Get prompt optimization

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `optimizationId` | path | Sí | string (uuid) | UUID of the prompt optimization.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Get prompt optimization

`application/json` · [PromptOptimization](schemas.md#promptoptimization)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | string (uuid) |   |
| `evaluationId` | Sí | string (uuid) |   |
| `sourceRunId` | Sí | string (uuid) |   |
| `status` | Sí | string |  enum: `["PENDING", "RUNNING", "COMPLETED", "FAILED"]` |
| `algorithm` | Sí | string |  enum: `["GEPA"]` |
| `metricIds` | Sí | array de string |   |
| `trainingCaseIds` | Sí | array de string (uuid) |   |
| `basePromptRef` | Sí | [PromptRef](schemas.md#promptref) | Prompt applied by a LITELLM target. Without version, the latest version is resolved and pinned in the run promptSnapshot when the run is scheduled. LOCAL prompts are rendered by Evalscore with the case variables and their messages are sent before the case messages; every template variable must exist in the variables of each scheduled case. LITELLM prompts are applied by the gateway with the pinned version and the case variables.  |
| `iterations` | Sí | integer |  default: `3`; minimum: `1`; maximum: `10` |
| `maxCandidates` | Sí | integer |  default: `3`; minimum: `1`; maximum: `5` |
| `randomSeed` | Sí | integer |  default: `0`; minimum: `0`; maximum: `2147483647` |
| `candidates` | Sí | array de [PromptOptimizationCandidate](schemas.md#promptoptimizationcandidate) |  maxItems: `5` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |
| `error` | No | string |  admite null |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompt-optimizations/658a4ad0-8f44-43e5-96e9-4dbc4776524c" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
  "evaluationId": "0567d696-faf6-424c-b2c1-6050fdf80df3",
  "sourceRunId": "2943c473-d196-461e-8706-76bab0aeeded",
  "status": "COMPLETED",
  "algorithm": "GEPA",
  "metricIds": [
    "exact"
  ],
  "trainingCaseIds": [
    "e9997ab0-abd2-48f5-8100-971bb7724d00",
    "8ade18cb-3a10-4097-8496-b19e054563be",
    "3423669b-305b-4504-946b-31c44ad996a5"
  ],
  "basePromptRef": {
    "source": "LOCAL",
    "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
    "version": 2
  },
  "iterations": 1,
  "maxCandidates": 2,
  "randomSeed": 42,
  "candidates": [
    {
      "promptRef": {
        "source": "LOCAL",
        "promptId": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
        "version": 1
      },
      "changedFromBase": false
    }
  ],
  "createdAt": "2026-12-30T21:38:25.111676Z",
  "updatedAt": "2026-12-30T21:39:09.040052Z",
  "error": null
}
```

## createOptimizationExperiment

**POST `/v1/prompt-optimizations/{optimizationId}/experiments`** — Compare base prompt and candidates

Desde un job completado crea un experimento con el prompt base y todos los candidatos sobre el dataset/scorecard de origen. No acepta una selección individual ni promociona un candidato. La respuesta enlaza los runs que deben terminar antes del análisis.

**Detalle del contrato:** Schedules a new experiment from a COMPLETED optimization, using the original full case and evaluation snapshots. The baseline uses the original pinned prompt; each candidate uses an OPTIMIZER version. Current evaluation edits do not affect the experiment. Repeated requests create separate experiments. Returns 422 unless the job completed with candidates.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `optimizationId` | path | Sí | string (uuid) | UUID of the prompt optimization.  |

Cuerpo obligatorio: `application/json`. Modelo: [CreateOptimizationExperimentRequest](schemas.md#createoptimizationexperimentrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `repetitions` | No | integer |  default: `1`; minimum: `1`; maximum: `10` |

No admite campos adicionales.


### Salida

HTTP **202** — Compare base prompt and candidates

`application/json` · [Experiment](schemas.md#experiment)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `variants` | Sí | array de [ExperimentVariant](schemas.md#experimentvariant) |  minItems: `2`; maxItems: `10` |
| `baselineVariant` | Sí | [VariantName](schemas.md#variantname) | Name of an experiment variant, unique within the experiment. minLength: `1`; maxLength: `100`; pattern: `"^[A-Za-z0-9][A-Za-z0-9_.-]*$"` |
| `repetitions` | Sí | integer |  minimum: `1`; maximum: `10` |
| `status` | Sí | [ExperimentStatus](schemas.md#experimentstatus) | Derived state of an experiment. RUNNING while a variant run or the requested arena is not terminal; FAILED when any variant run did not complete or the arena failed; COMPLETED otherwise. enum: `["RUNNING", "COMPLETED", "FAILED"]` |
| `arena` | No | [ArenaSettings](schemas.md#arenasettings) | Pairwise arena judged by the scorecard judge of the evaluation, which is then required. For every case and attempt the judge picks the best output among the variants that answered.  |
| `arenaStatus` | Sí | [ArenaStatus](schemas.md#arenastatus) | State of the pairwise arena. PENDING waits until every variant run is terminal. enum: `["NOT_REQUESTED", "PENDING", "RUNNING", "COMPLETED", "FAILED"]` |
| `arenaError` | No | string |  maxLength: `5000`; admite null |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/prompt-optimizations/658a4ad0-8f44-43e5-96e9-4dbc4776524c/experiments" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "name": "Comparar candidatos",
  "repetitions": 1
}
JSON
```

Respuesta ilustrativa HTTP 202:

```json
{
  "id": "e614af8e-70da-4b5c-83b3-433c89b36bdc",
  "name": "Comparar candidatos",
  "description": "Candidates from optimization 658a4ad0-8f44-43e5-96e9-4dbc4776524c",
  "evaluationId": "0567d696-faf6-424c-b2c1-6050fdf80df3",
  "variants": [
    {
      "name": "baseline",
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
      "runId": "b9d40079-8494-4f2b-bbed-b76be111ed08",
      "runStatus": "CREATED"
    },
    {
      "name": "candidate-1",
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
          "promptId": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
          "version": 1
        }
      },
      "runId": "8726c9df-6516-4a15-a843-a7fc1672ef89",
      "runStatus": "CREATED"
    }
  ],
  "baselineVariant": "baseline",
  "repetitions": 1,
  "status": "RUNNING",
  "arenaStatus": "NOT_REQUESTED",
  "arenaError": null,
  "createdAt": "2026-12-30T21:39:09.980173Z",
  "updatedAt": "2026-12-30T21:39:09.980173Z"
}
```

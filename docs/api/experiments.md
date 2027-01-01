# Experimentos

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listExperiments

**GET `/v1/experiments`** — List experiments

Lista experimentos del usuario, con filtros y paginación. Su estado agregado no sustituye los estados de los runs ni el estado de arena: consulta el detalle y leaderboard para el análisis.

**Detalle del contrato:** Returns a paginated list of experiments, optionally filtered by evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [ExperimentSortBy](schemas.md#experimentsortby) | Field used to sort experiments. enum: `["CREATED_AT", "NAME"]`; default: `"CREATED_AT"` |
| `evaluationId` | query | No | [UUID](schemas.md#uuid) | Return only experiments of this evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Experiments

`application/json` · [ExperimentListResponse](schemas.md#experimentlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [Experiment](schemas.md#experiment) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/experiments?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "e614af8e-70da-4b5c-83b3-433c89b36bdc",
      "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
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
          "runStatus": "COMPLETED"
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
          "runStatus": "COMPLETED"
        }
      ],
      "baselineVariant": "baseline",
      "repetitions": 1,
      "status": "COMPLETED",
      "arenaStatus": "NOT_REQUESTED",
      "arenaError": null,
      "createdAt": "2026-12-30T21:39:09.980173Z",
      "updatedAt": "2026-12-30T21:39:09.980173Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 19
  }
}
```

## createExperiment

**POST `/v1/experiments`** — Create an experiment

Crea entre 2 y 10 variantes de la misma evaluación, con nombres únicos y un baseline que debe estar entre ellas. Cada variante produce un run. Arena opcional utiliza el juez; el 202 inicia trabajo y no proporciona aún estadísticas finales.

**Detalle del contrato:** Captures the evaluation cases and scorecard and schedules one run per variant. Returns 422 for duplicate variant names, an unknown baseline variant, an arena without a scorecard judge or an unusable prompt, and 502 when a referenced remote prompt cannot be read.

### Entrada

Sin parámetros de ruta ni de consulta.

Cuerpo obligatorio: `application/json`. Modelo: [CreateExperimentRequest](schemas.md#createexperimentrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `variants` | Sí | array de [ExperimentVariantRequest](schemas.md#experimentvariantrequest) |  minItems: `2`; maxItems: `10` |
| `baselineVariant` | Sí | [VariantName](schemas.md#variantname) | Name of an experiment variant, unique within the experiment. minLength: `1`; maxLength: `100`; pattern: `"^[A-Za-z0-9][A-Za-z0-9_.-]*$"` |
| `repetitions` | No | integer | Attempts per case and variant. Defaults to the evaluation repetitions, capped at 10. minimum: `1`; maximum: `10`; admite null |
| `arena` | No | [ArenaSettings](schemas.md#arenasettings) | Pairwise arena judged by the scorecard judge of the evaluation, which is then required. For every case and attempt the judge picks the best output among the variants that answered.  |

No admite campos adicionales.


### Salida

HTTP **202** — Experiment accepted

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

Errores declarados: 400, 401, 404, 422, 500, 502. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/experiments" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "name": "Comparación de saludo",
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "variants": [
    {
      "name": "baseline",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0,
          "maxTokens": 32
        }
      }
    },
    {
      "name": "candidate",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0.2,
          "maxTokens": 32
        }
      }
    }
  ],
  "baselineVariant": "baseline",
  "repetitions": 1
}
JSON
```

Respuesta ilustrativa HTTP 202:

```json
{
  "id": "6384eca3-b311-4f1a-887e-b85da471af4f",
  "name": "Comparación de saludo",
  "description": "",
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "variants": [
    {
      "name": "baseline",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0,
          "maxTokens": 32
        }
      },
      "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
      "runStatus": "CREATED"
    },
    {
      "name": "candidate",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0.2,
          "maxTokens": 32
        }
      },
      "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
      "runStatus": "CREATED"
    }
  ],
  "baselineVariant": "baseline",
  "repetitions": 1,
  "status": "RUNNING",
  "arenaStatus": "NOT_REQUESTED",
  "arenaError": null,
  "createdAt": "2026-12-30T21:36:39.503756Z",
  "updatedAt": "2026-12-30T21:36:39.503756Z"
}
```

## getExperiment

**GET `/v1/experiments/{experimentId}`** — Get an experiment

Lee variantes, sus runId/runStatus y el estado de arena. Una arena puede fallar aunque las variantes ya tengan resultados; arenaError conserva ese contexto. Los scores agregados se consultan en leaderboard.

**Detalle del contrato:** Returns an experiment with the current status of its variant runs and arena.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `experimentId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the experiment.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Experiment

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


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/experiments/6384eca3-b311-4f1a-887e-b85da471af4f" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "6384eca3-b311-4f1a-887e-b85da471af4f",
  "name": "Web experiment smoke 2026-12-30T21:36:38.447Z",
  "description": "",
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "variants": [
    {
      "name": "baseline",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0,
          "maxTokens": 32
        },
        "maxAgentTurns": 5
      },
      "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
      "runStatus": "COMPLETED"
    },
    {
      "name": "candidate",
      "target": {
        "kind": "LITELLM",
        "profile": "local-gateway",
        "model": "local-model",
        "parameters": {
          "temperature": 0,
          "maxTokens": 32
        },
        "maxAgentTurns": 5
      },
      "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
      "runStatus": "COMPLETED"
    }
  ],
  "baselineVariant": "baseline",
  "repetitions": 1,
  "status": "COMPLETED",
  "arenaStatus": "NOT_REQUESTED",
  "arenaError": null,
  "createdAt": "2026-12-30T21:36:39.503756Z",
  "updatedAt": "2026-12-30T21:36:39.503756Z"
}
```

## getExperimentLeaderboard

**GET `/v1/experiments/{experimentId}/leaderboard`** — Get the experiment leaderboard

Devuelve ranking, fiabilidad, intervalos, costes, latencias, comparaciones pareadas y Pareto. ratingSource distingue Elo derivado de scores o arena. No conviertas costes desconocidos en cero ni ausencia de comparación en equivalencia entre variantes.

**Detalle del contrato:** Ranks the variants with bootstrap confidence intervals, pass@k, cost, latency, Elo, Pareto front, paired significance against the baseline and tool confusion. Returns 409 while the experiment is RUNNING.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `experimentId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the experiment.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Leaderboard

`application/json` · [Leaderboard](schemas.md#leaderboard)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `experimentId` | Sí | [UUID](schemas.md#uuid) |   |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `baselineVariant` | Sí | [VariantName](schemas.md#variantname) | Name of an experiment variant, unique within the experiment. minLength: `1`; maxLength: `100`; pattern: `"^[A-Za-z0-9][A-Za-z0-9_.-]*$"` |
| `k` | Sí | integer | Attempts per case used by passAtK and passHatK. minimum: `1` |
| `ratingSource` | Sí | [RatingSource](schemas.md#ratingsource) | Origin of the Elo ratings. ARENA uses the arena judge winners; SCORE uses per-case duels decided by the mean score. enum: `["SCORE", "ARENA"]` |
| `confidenceLevel` | Sí | number |  minimum: `0`; maximum: `1` |
| `bootstrapResamples` | Sí | integer |  minimum: `1` |
| `entries` | Sí | array de [LeaderboardEntry](schemas.md#leaderboardentry) |  maxItems: `10` |

No admite campos adicionales.


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/experiments/6384eca3-b311-4f1a-887e-b85da471af4f/leaderboard" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "experimentId": "6384eca3-b311-4f1a-887e-b85da471af4f",
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "baselineVariant": "baseline",
  "k": 1,
  "ratingSource": "SCORE",
  "confidenceLevel": 0.95,
  "bootstrapResamples": 1000,
  "entries": [
    {
      "variant": "baseline",
      "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
      "runStatus": "COMPLETED",
      "rank": 1,
      "attempts": {
        "total": 1,
        "passed": 0,
        "failed": 1,
        "errored": 0
      },
      "passRate": 0.0,
      "score": {
        "mean": 0.0,
        "lower": 0.0,
        "upper": 0.0
      },
      "metrics": [
        {
          "metricId": "exact",
          "kind": "EXACT_MATCH",
          "mean": 0.0,
          "lower": 0.0,
          "upper": 0.0,
          "passRate": 0.0
        }
      ],
      "passAtK": 0.0,
      "passHatK": 0.0,
      "meanCostUsd": null,
      "totalCostUsd": null,
      "latencyMs": {
        "p50": 555.0,
        "p95": 555.0
      },
      "elo": 1000.0,
      "wins": 0,
      "losses": 0,
      "ties": 1,
      "pareto": false,
      "toolConfusion": []
    },
    {
      "variant": "candidate",
      "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
      "runStatus": "COMPLETED",
      "rank": 2,
      "attempts": {
        "total": 1,
        "passed": 0,
        "failed": 1,
        "errored": 0
      },
      "passRate": 0.0,
      "score": {
        "mean": 0.0,
        "lower": 0.0,
        "upper": 0.0
      },
      "metrics": [
        {
          "metricId": "exact",
          "kind": "EXACT_MATCH",
          "mean": 0.0,
          "lower": 0.0,
          "upper": 0.0,
          "passRate": 0.0
        }
      ],
      "passAtK": 0.0,
      "passHatK": 0.0,
      "meanCostUsd": null,
      "totalCostUsd": null,
      "latencyMs": {
        "p50": 420.0,
        "p95": 420.0
      },
      "elo": 1000.0,
      "wins": 0,
      "losses": 0,
      "ties": 1,
      "pareto": true,
      "comparison": {
        "scoreDelta": 0.0,
        "lower": 0.0,
        "upper": 0.0,
        "pValue": 1.0,
        "significant": false,
        "sharedCases": 1
      },
      "toolConfusion": []
    }
  ]
}
```

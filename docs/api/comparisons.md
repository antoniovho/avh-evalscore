# Baselines, políticas y comparaciones

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## getEvaluationBaseline

**GET `/v1/evaluations/{evaluationId}/baseline`** — Get the evaluation baseline

Devuelve la referencia al run configurado como baseline, no una copia de sus resultados. Si no se ha configurado, puede responder 404. Utiliza runId para inspeccionar la evidencia.

**Detalle del contrato:** Returns the reference run of an evaluation; 404 when none is set.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation baseline

`application/json` · [EvaluationBaseline](schemas.md#evaluationbaseline)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `runId` | Sí | [UUID](schemas.md#uuid) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/e218dae0-50d2-45a9-bceb-0491900bacec/baseline" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
  "updatedAt": "2026-12-30T21:36:43.123962Z"
}
```

## setEvaluationBaseline

**PUT `/v1/evaluations/{evaluationId}/baseline`** — Set the evaluation baseline

Selecciona un run COMPLETED perteneciente a la misma suite. Sustituye una referencia anterior; no copia ni altera el run. Las comparaciones sin baseline explícito utilizarán esta referencia.

**Detalle del contrato:** Sets a run of the evaluation as its baseline. Returns 404 when the run does not exist, 409 when it is not COMPLETED and 422 when it belongs to another evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo obligatorio: `application/json`. Modelo: [SetEvaluationBaselineRequest](schemas.md#setevaluationbaselinerequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `runId` | Sí | [UUID](schemas.md#uuid) |   |

No admite campos adicionales.


### Salida

HTTP **200** — Evaluation baseline set

`application/json` · [EvaluationBaseline](schemas.md#evaluationbaseline)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `runId` | Sí | [UUID](schemas.md#uuid) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PUT "$API_URL/v1/evaluations/e218dae0-50d2-45a9-bceb-0491900bacec/baseline" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
  "updatedAt": "2026-12-30T21:36:43.123962Z"
}
```

## deleteEvaluationBaseline

**DELETE `/v1/evaluations/{evaluationId}/baseline`** — Clear the evaluation baseline

Quita la referencia de baseline. No borra el run que la ocupaba. La respuesta 204 no contiene cuerpo; las comparaciones posteriores necesitarán otro baseline explícito o configurado.

**Detalle del contrato:** Removes the baseline of an evaluation; 404 when none is set.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **204** — Evaluation baseline cleared

Sin cuerpo. No intentes deserializar JSON tras un 204.

Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X DELETE "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/baseline" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 204:

```http
HTTP/1.1 204 No Content
```

## getEvaluationGatePolicy

**GET `/v1/evaluations/{evaluationId}/gate-policy`** — Get the evaluation gate policy

Lee las reglas vigentes de la suite y su errorPolicy. Un 404 por ausencia de política no equivale a una política permisiva. Los límites relativos, como maxCostIncrease, usan proporciones: 0.2 representa 20 %.

**Detalle del contrato:** Returns the quality gate of an evaluation; 404 when none is set.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Gate policy

`application/json` · [GatePolicy](schemas.md#gatepolicy)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `minPassRate` | No | number |  minimum: `0`; maximum: `1`; admite null |
| `maxScoreDrop` | No | number |  minimum: `0`; maximum: `1`; admite null |
| `maxCostIncrease` | No | number |  minimum: `0`; maximum: `100`; admite null |
| `requiredMetrics` | Sí | array de [MetricId](schemas.md#metricid) |  maxItems: `50` |
| `errorPolicy` | Sí | [GateErrorPolicy](schemas.md#gateerrorpolicy) | How attempts that ended in ERROR are treated by the gate. FAIL counts them as failed attempts and as failed required metrics; EXCLUDE ignores them. enum: `["FAIL", "EXCLUDE"]`; default: `"FAIL"` |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/e218dae0-50d2-45a9-bceb-0491900bacec/gate-policy" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "minPassRate": 1.0,
  "maxScoreDrop": 0.1,
  "maxCostIncrease": null,
  "requiredMetrics": [],
  "errorPolicy": "FAIL",
  "updatedAt": "2026-12-30T21:36:38.569487Z"
}
```

## setEvaluationGatePolicy

**PUT `/v1/evaluations/{evaluationId}/gate-policy`** — Set the evaluation gate policy

Reemplaza las reglas. minPassRate establece un mínimo; maxScoreDrop una caída máxima; maxCostIncrease un aumento relativo máximo. requiredMetrics exige métricas concretas y errorPolicy controla cómo se tratan los errores.

**Detalle del contrato:** Creates or replaces the quality gate of an evaluation. Returns 422 when no rule is set or a required metric is not in the current scorecard.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Cuerpo obligatorio: `application/json`. Modelo: [GatePolicyRequest](schemas.md#gatepolicyrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `minPassRate` | No | number |  minimum: `0`; maximum: `1`; admite null |
| `maxScoreDrop` | No | number | Largest allowed drop of the mean score against the baseline. minimum: `0`; maximum: `1`; admite null |
| `maxCostIncrease` | No | number | Largest allowed relative increase of the total target cost, e.g. 0.2 is 20%. minimum: `0`; maximum: `100`; admite null |
| `requiredMetrics` | No | array de [MetricId](schemas.md#metricid) |  maxItems: `50`; uniqueItems: `true` |
| `errorPolicy` | No | [GateErrorPolicy](schemas.md#gateerrorpolicy) | How attempts that ended in ERROR are treated by the gate. FAIL counts them as failed attempts and as failed required metrics; EXCLUDE ignores them. enum: `["FAIL", "EXCLUDE"]`; default: `"FAIL"` |

No admite campos adicionales.


### Salida

HTTP **200** — Gate policy set

`application/json` · [GatePolicy](schemas.md#gatepolicy)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `evaluationId` | Sí | [UUID](schemas.md#uuid) |   |
| `minPassRate` | No | number |  minimum: `0`; maximum: `1`; admite null |
| `maxScoreDrop` | No | number |  minimum: `0`; maximum: `1`; admite null |
| `maxCostIncrease` | No | number |  minimum: `0`; maximum: `100`; admite null |
| `requiredMetrics` | Sí | array de [MetricId](schemas.md#metricid) |  maxItems: `50` |
| `errorPolicy` | Sí | [GateErrorPolicy](schemas.md#gateerrorpolicy) | How attempts that ended in ERROR are treated by the gate. FAIL counts them as failed attempts and as failed required metrics; EXCLUDE ignores them. enum: `["FAIL", "EXCLUDE"]`; default: `"FAIL"` |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PUT "$API_URL/v1/evaluations/e218dae0-50d2-45a9-bceb-0491900bacec/gate-policy" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "minPassRate": 1,
  "maxScoreDrop": 0.1,
  "errorPolicy": "FAIL"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "evaluationId": "e218dae0-50d2-45a9-bceb-0491900bacec",
  "minPassRate": 1.0,
  "maxScoreDrop": 0.1,
  "maxCostIncrease": null,
  "requiredMetrics": [],
  "errorPolicy": "FAIL",
  "updatedAt": "2026-12-30T21:36:38.569487Z"
}
```

## deleteEvaluationGatePolicy

**DELETE `/v1/evaluations/{evaluationId}/gate-policy`** — Delete the evaluation gate policy

Elimina la política vigente sin borrar runs, comparaciones ni baseline. No convierte los runs en aprobados automáticamente. Devuelve 204 sin JSON.

**Detalle del contrato:** Removes the quality gate of an evaluation; 404 when none is set.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **204** — Gate policy deleted

Sin cuerpo. No intentes deserializar JSON tras un 204.

Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X DELETE "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/gate-policy" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 204:

```http
HTTP/1.1 204 No Content
```

## compareEvaluationRun

**GET `/v1/evaluation-runs/{runId}/comparison`** — Compare a run with a baseline

Compara un candidato COMPLETED con otro run compatible de la misma suite. baselineRunId opcional reemplaza al baseline configurado. Los deltas son candidato menos baseline; gate puede faltar si no hay política. Consulta el detalle de casos, no solo el resumen.

**Detalle del contrato:** Compares a run with another run of the same evaluation, by default its baseline. Returns 409 when either run is not COMPLETED and 422 when there is no baseline or the baseline belongs to another evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `baselineRunId` | query | No | [UUID](schemas.md#uuid) | Run used as the reference. When omitted, the baseline run of the evaluation is used; 422 is returned if the evaluation has no baseline.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Run comparison

`application/json` · [RunComparison](schemas.md#runcomparison)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `runId` | Sí | [UUID](schemas.md#uuid) |   |
| `baselineRunId` | Sí | [UUID](schemas.md#uuid) |   |
| `summary` | Sí | [ComparisonSummary](schemas.md#comparisonsummary) | Statistics of both runs and the candidate minus baseline deltas. costIncrease is relative to the baseline cost and null when either cost is unknown or the baseline cost is zero.  |
| `metrics` | Sí | array de [MetricComparison](schemas.md#metriccomparison) | Metrics scored in either run, in the order of the candidate scorecard followed by metrics only present in the baseline. maxItems: `200` |
| `cases` | Sí | array de [CaseComparison](schemas.md#casecomparison) | Cases of either run ordered by change (REGRESSION, IMPROVEMENT, REMOVED, ADDED, UNCHANGED) and then by case id. Only the first 10000 are listed; regressions and improvements count every case. maxItems: `10000` |
| `regressions` | Sí | integer |  minimum: `0` |
| `improvements` | Sí | integer |  minimum: `0` |
| `significance` | Sí | [PairedComparison](schemas.md#pairedcomparison) | Paired bootstrap of the candidate minus baseline mean score over the cases scored in both runs. pValue is twice the smaller tail of the bootstrap distribution around zero; significant is true when the 95% interval excludes zero. Null bounds mean there were no shared cases.  |
| `gate` | No | [GateVerdict](schemas.md#gateverdict) | Deterministic verdict of the evaluation gate policy for a run.  |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad/comparison" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
  "baselineRunId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
  "summary": {
    "baseline": {
      "runId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
      "attempts": {
        "total": 1,
        "passed": 0,
        "failed": 1,
        "errored": 0
      },
      "cases": 1,
      "passRate": 0.0,
      "meanScore": 0.0,
      "totalCostUsd": null,
      "latencyMs": {
        "p50": 555.0,
        "p95": 555.0
      }
    },
    "candidate": {
      "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
      "attempts": {
        "total": 1,
        "passed": 0,
        "failed": 1,
        "errored": 0
      },
      "cases": 1,
      "passRate": 0.0,
      "meanScore": 0.0,
      "totalCostUsd": null,
      "latencyMs": {
        "p50": 420.0,
        "p95": 420.0
      }
    },
    "passRateDelta": 0.0,
    "scoreDelta": 0.0,
    "costIncrease": null
  },
  "metrics": [
    {
      "metricId": "exact",
      "kind": "EXACT_MATCH",
      "baselineMean": 0.0,
      "candidateMean": 0.0,
      "delta": 0.0,
      "baselinePassRate": 0.0,
      "candidatePassRate": 0.0
    }
  ],
  "cases": [
    {
      "caseId": "d313d8f9-8d30-46e7-8650-9b6138dcf1ee",
      "baselineScore": 0.0,
      "candidateScore": 0.0,
      "delta": 0.0,
      "baselinePassRate": 0.0,
      "candidatePassRate": 0.0,
      "change": "UNCHANGED"
    }
  ],
  "regressions": 0,
  "improvements": 0,
  "significance": {
    "scoreDelta": 0.0,
    "lower": 0.0,
    "upper": 0.0,
    "pValue": 1.0,
    "significant": false,
    "sharedCases": 1
  },
  "gate": {
    "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
    "baselineRunId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
    "verdict": "FAIL",
    "checks": [
      {
        "rule": "MIN_PASS_RATE",
        "status": "FAILED",
        "actual": 0.0,
        "limit": 1.0,
        "detail": "Pass rate 0.00 is below 1.00."
      },
      {
        "rule": "MAX_SCORE_DROP",
        "status": "PASSED",
        "actual": 0.0,
        "limit": 0.1,
        "detail": "Mean score drop 0.00 is within 0.10."
      }
    ]
  }
}
```

## getEvaluationRunGate

**GET `/v1/evaluation-runs/{runId}/gate`** — Evaluate the gate for a run

Calcula el veredicto usando la política de la suite y el baseline requerido por sus reglas. Lee cada check con actual, limit, status y detail para explicar el resultado; no ejecuta nuevamente el target.

**Detalle del contrato:** Checks a run against the gate policy of its evaluation, using the evaluation baseline for relative rules. Returns 404 when the evaluation has no gate policy and 409 when the run is not COMPLETED. Relative rules are SKIPPED without a usable baseline.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Gate verdict

`application/json` · [GateVerdict](schemas.md#gateverdict)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `runId` | Sí | [UUID](schemas.md#uuid) |   |
| `baselineRunId` | No | [UUID](schemas.md#uuid) |   |
| `verdict` | Sí | [GateVerdictValue](schemas.md#gateverdictvalue) | PASS when no check FAILED. enum: `["PASS", "FAIL"]` |
| `checks` | Sí | array de [GateCheck](schemas.md#gatecheck) |  maxItems: `60` |

No admite campos adicionales.


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad/gate" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "runId": "4bf512c7-9fe3-4c80-9a6e-ccd4d5b884ad",
  "baselineRunId": "de1bb163-34d0-4a9e-9359-231795b3d67d",
  "verdict": "FAIL",
  "checks": [
    {
      "rule": "MIN_PASS_RATE",
      "status": "FAILED",
      "actual": 0.0,
      "limit": 1.0,
      "detail": "Pass rate 0.00 is below 1.00."
    },
    {
      "rule": "MAX_SCORE_DROP",
      "status": "PASSED",
      "actual": 0.0,
      "limit": 0.1,
      "detail": "Mean score drop 0.00 is within 0.10."
    }
  ]
}
```

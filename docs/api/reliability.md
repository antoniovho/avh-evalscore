# Fiabilidad, anotaciones y calibración

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## getEvaluationCalibration

**GET `/v1/evaluations/{evaluationId}/calibration`** — Get evaluation judge calibration

Agrega anotaciones de runs completados cuyo scorecard coincide con el actual. runIds indica la evidencia incluida y excludedRunIds la descartada. Cambiar umbrales de la suite puede excluir runs antiguos; la respuesta no modifica el scorecard.

**Detalle del contrato:** Aggregate current human annotations from COMPLETED runs whose immutable scorecard equals the current evaluation scorecard. Excluded historical run IDs are returned explicitly. Unknown evaluation returns 404. No annotations produces empty statistics for every configured metric. Suggestions never change the scorecard.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `evaluationId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Evaluation calibration

`application/json` · [EvaluationCalibration](schemas.md#evaluationcalibration)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `evaluationId` | Sí | string (uuid) |   |
| `runIds` | Sí | array de string (uuid) | Compatible annotated runs contributing evidence, ordered by UUID.  |
| `excludedRunIds` | Sí | array de string (uuid) | Annotated runs excluded because their status or snapshotted scorecard is incompatible.  |
| `metrics` | Sí | array de [MetricCalibration](schemas.md#metriccalibration) |   |


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluations/f17f8f81-d0e5-4609-8a87-fb52478e87ef/calibration" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "evaluationId": "f17f8f81-d0e5-4609-8a87-fb52478e87ef",
  "runIds": [],
  "excludedRunIds": [],
  "metrics": [
    {
      "metricId": "exact",
      "annotations": 0,
      "labeledPairs": 0,
      "scoredPairs": 0,
      "excluded": 0,
      "confusion": {
        "truePositive": 0,
        "falsePositive": 0,
        "trueNegative": 0,
        "falseNegative": 0
      },
      "agreement": null,
      "cohenKappa": null,
      "spearman": null,
      "suggestedThreshold": null,
      "suggestedAgreement": null
    }
  ]
}
```

## getEvaluationRunReliability

**GET `/v1/evaluation-runs/{runId}/reliability`** — Get run reliability

Requiere un run COMPLETED. k selecciona el tamaño de muestra por caso: no crea intentos nuevos. passAtK y passHatK agregan los casos con igual peso, ERROR cuenta como fallo y null indica ausencia de datos. k mayor que la muestra disponible produce 422.

**Detalle del contrato:** Requires COMPLETED (otherwise 409). Unknown run returns 404. Errors count as failures. No clamping of k; insufficient attempts return 422.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `k` | query | No | integer | Number of attempts sampled without replacement per case. default: `1`; minimum: `1`; maximum: `100` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Get run reliability

`application/json` · [RunReliability](schemas.md#runreliability)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `runId` | Sí | string (uuid) |   |
| `k` | Sí | integer |  minimum: `1` |
| `passAtK` | Sí | number (double) | Equal-weight mean across cases; null for an empty run. minimum: `0`; maximum: `1`; admite null |
| `passHatK` | Sí | number (double) | Equal-weight mean across cases; null for an empty run. minimum: `0`; maximum: `1`; admite null |
| `cases` | Sí | array de [CaseReliability](schemas.md#casereliability) |   |


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/reliability?k=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "runId": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "k": 1,
  "passAtK": 0.5,
  "passHatK": 0.5,
  "cases": [
    {
      "caseId": "221f6101-eba2-4d46-9c91-cc180fa4d44f",
      "attempts": 1,
      "passed": 0,
      "passAtK": 0.0,
      "passHatK": 0.0
    },
    {
      "caseId": "73a4acb6-a5f3-4000-ab44-6e68b078a59a",
      "attempts": 1,
      "passed": 1,
      "passAtK": 1.0,
      "passHatK": 1.0
    }
  ]
}
```

## getEvaluationRunCalibration

**GET `/v1/evaluation-runs/{runId}/calibration`** — Get judge calibration

Devuelve las métricas en orden del snapshot con sus anotaciones actuales. Lee counts, agreement y confusion juntos: una anotación sin etiqueta no contribuye al acuerdo. Los umbrales sugeridos son informativos.

**Detalle del contrato:** Requires COMPLETED (otherwise 409). Unknown run returns 404. Uses the immutable scorecard and judge verdicts. Threshold suggestions do not modify the evaluation.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Get judge calibration

`application/json` · [RunCalibration](schemas.md#runcalibration)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `runId` | Sí | string (uuid) |   |
| `metrics` | Sí | array de [MetricCalibration](schemas.md#metriccalibration) |   |


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/calibration" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "runId": "7e4d4cbc-afa3-47db-9931-209a6d78145c",
  "metrics": [
    {
      "metricId": "exact",
      "annotations": 0,
      "labeledPairs": 0,
      "scoredPairs": 0,
      "excluded": 0,
      "confusion": {
        "truePositive": 0,
        "falsePositive": 0,
        "trueNegative": 0,
        "falseNegative": 0
      },
      "agreement": null,
      "cohenKappa": null,
      "spearman": null,
      "suggestedThreshold": null,
      "suggestedAgreement": null
    }
  ]
}
```

## getResultAnnotation

**GET `/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}`** — Get a human annotation

Recupera la anotación vigente del resultado/métrica de un run COMPLETED. Un 404 puede significar que aún no hay anotación. No hay un historial de revisiones en esta respuesta.

**Detalle del contrato:** Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `resultId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation result attempt.  |
| `metricId` | path | Sí | string | Metric identifier in the result. minLength: `1`; maxLength: `100` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Get a human annotation

`application/json` · [Annotation](schemas.md#annotation)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `resultId` | Sí | string (uuid) |   |
| `metricId` | Sí | string |  minLength: `1`; maxLength: `100` |
| `updatedAt` | Sí | string (date-time) |   |
| `passed` | Sí | boolean | Explicit human pass/fail label. Not inferred from score. admite null |
| `score` | Sí | number (double) | Human score, independently optional. minimum: `0`; maximum: `1`; admite null |
| `comment` | Sí | string |  maxLength: `4000`; admite null |


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/results/978ba46d-ac06-40fe-88c7-a2aacec7377d/annotations/exact" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "resultId": "978ba46d-ac06-40fe-88c7-a2aacec7377d",
  "metricId": "exact",
  "passed": false,
  "score": 0,
  "comment": "Revisión humana de ejemplo",
  "updatedAt": "2026-12-31T10:00:00Z"
}
```

## setResultAnnotation

**PUT `/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}`** — Replace a human annotation

Sustituye la anotación completa. Debe haber etiqueta passed, score o ambos; score no infiere passed. false y 0 son válidos. Los campos que se vacían quedan vacíos, y updatedAt identifica la última escritura; el resultado del juez no cambia.

**Detalle del contrato:** Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. At least one non-null passed or score is required (422). One current annotation per result and metric; last write wins.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `resultId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation result attempt.  |
| `metricId` | path | Sí | string | Metric identifier in the result. minLength: `1`; maxLength: `100` |

Cuerpo obligatorio: `application/json`. Modelo: [AnnotationRequest](schemas.md#annotationrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `passed` | No | boolean | Explicit human pass/fail label. Not inferred from score. admite null |
| `score` | No | number (double) | Human score, independently optional. minimum: `0`; maximum: `1`; admite null |
| `comment` | No | string |  maxLength: `4000`; admite null |


### Salida

HTTP **200** — Replace a human annotation

`application/json` · [Annotation](schemas.md#annotation)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `resultId` | Sí | string (uuid) |   |
| `metricId` | Sí | string |  minLength: `1`; maxLength: `100` |
| `updatedAt` | Sí | string (date-time) |   |
| `passed` | Sí | boolean | Explicit human pass/fail label. Not inferred from score. admite null |
| `score` | Sí | number (double) | Human score, independently optional. minimum: `0`; maximum: `1`; admite null |
| `comment` | Sí | string |  maxLength: `4000`; admite null |


Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PUT "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/results/978ba46d-ac06-40fe-88c7-a2aacec7377d/annotations/exact" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "passed": false,
  "score": 0,
  "comment": "Revisión humana de ejemplo"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "resultId": "978ba46d-ac06-40fe-88c7-a2aacec7377d",
  "metricId": "exact",
  "passed": false,
  "score": 0,
  "comment": "Revisión humana de ejemplo",
  "updatedAt": "2026-12-31T10:00:00Z"
}
```

## deleteResultAnnotation

**DELETE `/v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}`** — Delete a human annotation

Elimina únicamente la anotación humana del resultado/métrica. Requiere un run completado y devuelve 204 sin JSON. El intento, sus scores originales y sus trazas permanecen.

**Detalle del contrato:** Requires a COMPLETED run (otherwise 409). Unknown run, result or metric returns 404. Result must belong to run. Errored metrics may be annotated but are excluded from calibration. Missing annotation returns 404.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `runId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation run.  |
| `resultId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the evaluation result attempt.  |
| `metricId` | path | Sí | string | Metric identifier in the result. minLength: `1`; maxLength: `100` |

Sin cuerpo de petición.

### Salida

HTTP **204** — Delete a human annotation

Sin cuerpo. No intentes deserializar JSON tras un 204.

Errores declarados: 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X DELETE "$API_URL/v1/evaluation-runs/7e4d4cbc-afa3-47db-9931-209a6d78145c/results/978ba46d-ac06-40fe-88c7-a2aacec7377d/annotations/exact" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 204:

```http
HTTP/1.1 204 No Content
```

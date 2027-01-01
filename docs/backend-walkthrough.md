# Recorrido completo del backend

[Guía](user-guide.md) · [Referencia de cada endpoint](api/index.md)

Este recorrido crea una evaluación, un caso y dos trazas sintéticas. Ejecuta ambas
contra EXACT_MATCH, establece un baseline, configura una política, comprueba una
regresión y anota el resultado. No requiere Ollama, LiteLLM ni claves comerciales:
la evidencia se importa y el target no se invoca. Solo necesitas `make up`, Bash,
`curl` y `jq`.

## Ejecutarlo

Desde la raíz, con la API saludable:

```bash
make up
EVALSCORE_GUIDE_WRITE=1 bash docs/examples/backend-walkthrough.sh
```

[El script completo](examples/backend-walkthrough.sh) contiene todas las peticiones,
extrae los IDs con `jq`, espera los estados terminales con un límite de tiempo y
comprueba las respuestas. Se detiene ante un error HTTP o una assertion fallida.
Conserva datos sintéticos para inspeccionarlos, salvo la anotación que elimina al
final. Cada ejecución crea otra suite; no es una limpieza ni una migración.

Opcionalmente, selecciona otro puerto **local** y token:

```bash
API_URL=http://127.0.0.1:8080 TOKEN=local-development \
  EVALSCORE_GUIDE_WRITE=1 bash docs/examples/backend-walkthrough.sh
```

## Qué hace cada paso y qué debe responder

| Paso | Operación | Entrada y resultado esperado |
| --- | --- | --- |
| 1 | POST `/v1/evaluations` | Suite HTTP con perfil no disponible, scorecard `exact`, 3 repeticiones; devuelve 201 y `id` |
| 2 | POST `/v1/evaluations/{id}/cases` | Caso SINGLE_TURN, referencia `READY`; devuelve 201 y `caseId` |
| 3 | POST `/v1/traces` | Traza final `READY` y paso MODEL sintético OK; devuelve 200 con UUID del snapshot |
| 4 | POST `/v1/evaluations/{id}/trace-runs` | Binding entre caso y snapshot; devuelve 202 con `runId` |
| 5 | GET `/v1/evaluation-runs/{runId}` | Espera COMPLETED; score 1, un aprobado, cero errores; snapshot usa una repetición |
| 6 | Repetir 3–5 con `WRONG` | Segundo run completado, score 0, un fallo de calidad y cero errores |
| 7 | PUT `/v1/evaluations/{id}/baseline` | Primer run; devuelve la referencia configurada |
| 8 | PUT `/v1/evaluations/{id}/gate-policy` | minPassRate 1, maxScoreDrop 0, requiredMetrics `["exact"]`, errorPolicy FAIL |
| 9 | GET `/v1/evaluation-runs/{candidateId}/comparison` | Una regresión, scoreDelta -1 y gate FAIL |
| 10 | PUT `/v1/evaluation-runs/{id}/results/{resultId}/annotations/exact` | Etiqueta false, score 0; conserva ambos valores explícitos |
| 11 | GET `/v1/evaluation-runs/{id}/calibration` | Un verdadero negativo y agreement 1, porque humano y juez coinciden en fallar |
| 12 | DELETE de la anotación | 204 sin cuerpo; la evidencia original del juez permanece |
| 13 | GET evaluación | Sus repeticiones siguen siendo 3: el modo IMPORTED no las modificó |

No confundas los dos “1”: el primer run tiene score 1 por responder correctamente;
el segundo tiene agreement 1 porque el humano coincide con un **fallo** del juez.
El ejemplo comprueba valores esperados calculados a partir de las entradas, no solo
que los endpoints respondan 200.

## Resultado final

El script imprime:

```text
Verified: pass=1, candidate score=0, regression=-1, gate=FAIL, human agreement=1.
Evaluation: <UUID creado>
Baseline: <UUID del run READY>
Candidate: <UUID del run WRONG>
Synthetic data retained. Annotation deleted; baseline and policy retained for inspection.
```

Si tienes el frontend arrancado, abre `/evaluations/<UUID>` y `/runs/<UUID>` para
inspeccionar la misma evidencia. El run candidato permite **Compare run**, que utiliza
el baseline configurado; la UI debe mostrar la regresión y el gate FAIL.

## Pasar a ejecuciones con modelos

Para generación activa, arranca `make demo` y utiliza un target LITELLM con
`profile=local-gateway` y `model=local-model`. Programa el run ordinario con
[POST de runs](api/runs.md#scheduleevaluationrun), en lugar de `trace-runs`.
El target producirá una respuesta nueva: no asumas que será exactamente READY.

Para cubrir flujos más largos con sus propias entradas, espera y assertions, usa:

```bash
# Desde web/, con web y demo arrancados
WEB_SMOKE_WRITE=1 pnpm test:live
WEB_SMOKE_WRITE=1 pnpm test:live:experiments
WEB_SMOKE_WRITE=1 pnpm test:live:prompts
WEB_SMOKE_WRITE=1 pnpm test:live:reliability
WEB_SMOKE_WRITE=1 pnpm test:live:traces
```

Deja una ventana de 61 segundos entre flujos que compartan usuario, o usa
`WEB_SMOKE_WRITE=1 pnpm test:live:all`, que ya incorpora esas pausas. El recorrido
GEPA necesita un run fuente con prompt LOCAL, juez y fallos de calidad suficientes;
el recorrido offline anterior no cumple esa precondición. Las fichas de
[optimización](api/optimizations.md) y la [guía de la UI](user-guide.md#prompts-y-optimización)
explican las entradas y salidas.

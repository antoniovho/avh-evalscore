# Índice de endpoints

Contrato OpenAPI 0.9.0. Generado y validado desde el bundle fijado.

[Convenciones, autenticación y errores](README.md) · [Modelos y campos](schemas.md)

## Fiabilidad, anotaciones y calibración

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/evaluations/{evaluationId}/calibration` | [getEvaluationCalibration](reliability.md#getevaluationcalibration) |
| `GET /v1/evaluation-runs/{runId}/reliability` | [getEvaluationRunReliability](reliability.md#getevaluationrunreliability) |
| `GET /v1/evaluation-runs/{runId}/calibration` | [getEvaluationRunCalibration](reliability.md#getevaluationruncalibration) |
| `GET /v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}` | [getResultAnnotation](reliability.md#getresultannotation) |
| `PUT /v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}` | [setResultAnnotation](reliability.md#setresultannotation) |
| `DELETE /v1/evaluation-runs/{runId}/results/{resultId}/annotations/{metricId}` | [deleteResultAnnotation](reliability.md#deleteresultannotation) |

## Evaluaciones y casos

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/evaluations` | [listEvaluations](evaluations.md#listevaluations) |
| `POST /v1/evaluations` | [createEvaluation](evaluations.md#createevaluation) |
| `GET /v1/evaluations/{evaluationId}` | [getEvaluation](evaluations.md#getevaluation) |
| `PATCH /v1/evaluations/{evaluationId}` | [updateEvaluation](evaluations.md#updateevaluation) |
| `GET /v1/evaluations/{evaluationId}/cases` | [listEvaluationCases](evaluations.md#listevaluationcases) |
| `POST /v1/evaluations/{evaluationId}/cases` | [createEvaluationCase](evaluations.md#createevaluationcase) |
| `POST /v1/evaluations/{evaluationId}/cases:import` | [importEvaluationCases](evaluations.md#importevaluationcases) |
| `GET /v1/evaluations/{evaluationId}/cases:export` | [exportEvaluationCases](evaluations.md#exportevaluationcases) |
| `GET /v1/evaluations/{evaluationId}/cases/{caseId}` | [getEvaluationCase](evaluations.md#getevaluationcase) |
| `PATCH /v1/evaluations/{evaluationId}/cases/{caseId}` | [updateEvaluationCase](evaluations.md#updateevaluationcase) |

## Ejecuciones y resultados

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/evaluations/{evaluationId}/cases/{caseId}/runs` | [listEvaluationCaseRuns](runs.md#listevaluationcaseruns) |
| `POST /v1/evaluations/{evaluationId}/cases/{caseId}/runs` | [scheduleEvaluationCaseRun](runs.md#scheduleevaluationcaserun) |
| `GET /v1/evaluations/{evaluationId}/runs` | [listEvaluationRuns](runs.md#listevaluationruns) |
| `POST /v1/evaluations/{evaluationId}/runs` | [scheduleEvaluationRun](runs.md#scheduleevaluationrun) |
| `GET /v1/evaluation-runs/{runId}` | [getEvaluationRun](runs.md#getevaluationrun) |
| `GET /v1/evaluation-runs/{runId}/results` | [listEvaluationRunResults](runs.md#listevaluationrunresults) |
| `GET /v1/evaluation-runs/{runId}/results/{resultId}/trace` | [getEvaluationRunResultTrace](runs.md#getevaluationrunresulttrace) |
| `POST /v1/evaluation-runs/{runId}/cancellations` | [cancelEvaluationRun](runs.md#cancelevaluationrun) |

## Baselines, políticas y comparaciones

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/evaluations/{evaluationId}/baseline` | [getEvaluationBaseline](comparisons.md#getevaluationbaseline) |
| `PUT /v1/evaluations/{evaluationId}/baseline` | [setEvaluationBaseline](comparisons.md#setevaluationbaseline) |
| `DELETE /v1/evaluations/{evaluationId}/baseline` | [deleteEvaluationBaseline](comparisons.md#deleteevaluationbaseline) |
| `GET /v1/evaluations/{evaluationId}/gate-policy` | [getEvaluationGatePolicy](comparisons.md#getevaluationgatepolicy) |
| `PUT /v1/evaluations/{evaluationId}/gate-policy` | [setEvaluationGatePolicy](comparisons.md#setevaluationgatepolicy) |
| `DELETE /v1/evaluations/{evaluationId}/gate-policy` | [deleteEvaluationGatePolicy](comparisons.md#deleteevaluationgatepolicy) |
| `GET /v1/evaluation-runs/{runId}/comparison` | [compareEvaluationRun](comparisons.md#compareevaluationrun) |
| `GET /v1/evaluation-runs/{runId}/gate` | [getEvaluationRunGate](comparisons.md#getevaluationrungate) |

## Experimentos

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/experiments` | [listExperiments](experiments.md#listexperiments) |
| `POST /v1/experiments` | [createExperiment](experiments.md#createexperiment) |
| `GET /v1/experiments/{experimentId}` | [getExperiment](experiments.md#getexperiment) |
| `GET /v1/experiments/{experimentId}/leaderboard` | [getExperimentLeaderboard](experiments.md#getexperimentleaderboard) |

## Prompts y versiones

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/prompts` | [listPrompts](prompts.md#listprompts) |
| `POST /v1/prompts` | [createPrompt](prompts.md#createprompt) |
| `GET /v1/prompts/{promptId}` | [getPrompt](prompts.md#getprompt) |
| `PATCH /v1/prompts/{promptId}` | [updatePrompt](prompts.md#updateprompt) |
| `GET /v1/prompts/{promptId}/versions` | [listPromptVersions](prompts.md#listpromptversions) |
| `POST /v1/prompts/{promptId}/versions` | [createPromptVersion](prompts.md#createpromptversion) |
| `GET /v1/prompts/{promptId}/versions/{version}` | [getPromptVersion](prompts.md#getpromptversion) |

## Catálogos de métricas y proveedores

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/catalog/metrics` | [listCatalogMetrics](catalog.md#listcatalogmetrics) |
| `GET /v1/catalog/judge-profiles` | [listJudgeProfiles](catalog.md#listjudgeprofiles) |
| `GET /v1/catalog/judge-profiles/{profileName}/models` | [listJudgeProfileModels](catalog.md#listjudgeprofilemodels) |
| `GET /v1/catalog/target-profiles` | [listTargetProfiles](catalog.md#listtargetprofiles) |
| `GET /v1/catalog/target-profiles/{targetKind}/{profileName}/models` | [listTargetProfileModels](catalog.md#listtargetprofilemodels) |
| `GET /v1/catalog/target-profiles/{targetKind}/{profileName}/prompts` | [listTargetProfilePrompts](catalog.md#listtargetprofileprompts) |
| `GET /v1/catalog/target-profiles/{targetKind}/{profileName}/prompts/{promptId}` | [getTargetProfilePrompt](catalog.md#gettargetprofileprompt) |

## Salud del servicio

| Método y ruta | Operación |
| --- | --- |
| `GET /health/live` | [getLiveness](health.md#getliveness) |
| `GET /health/ready` | [getReadiness](health.md#getreadiness) |

## Optimización de prompts

| Método y ruta | Operación |
| --- | --- |
| `GET /v1/prompt-optimizations` | [listPromptOptimizations](optimizations.md#listpromptoptimizations) |
| `POST /v1/prompt-optimizations` | [createPromptOptimization](optimizations.md#createpromptoptimization) |
| `GET /v1/prompt-optimizations/{optimizationId}` | [getPromptOptimization](optimizations.md#getpromptoptimization) |
| `POST /v1/prompt-optimizations/{optimizationId}/experiments` | [createOptimizationExperiment](optimizations.md#createoptimizationexperiment) |

## Trazas importadas

| Método y ruta | Operación |
| --- | --- |
| `POST /v1/traces` | [importTraces](traces.md#importtraces) |
| `GET /v1/traces` | [listImportedTraces](traces.md#listimportedtraces) |
| `GET /v1/traces/{traceId}` | [getImportedTrace](traces.md#getimportedtrace) |
| `POST /v1/evaluations/{evaluationId}/trace-runs` | [scheduleTraceRun](traces.md#scheduletracerun) |

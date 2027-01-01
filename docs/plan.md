# avh-evalscore v2 — Plan de evolución (backend + frontend)

## 0. Estado actual (2026-12-23)

| Hito | Estado | Referencias |
|---|---|---|
| Fase 0 · dominio (GH-12) | ✅ mergeado | #12, #13 |
| Capas de aplicación e infraestructura (fuera del plan original) | ✅ mergeado | #15/#16, #17/#18 |
| Intentos `ERROR` por intento, `summary` del run, sin tareas huérfanas (`TaskGroup`) | ✅ mergeado · contrato 0.1.3 | #19/#22, app-devtools#78/#79 |
| `deepeval` fijado a la minor 4.3 | ✅ mergeado | #23/#24 |
| Trazas completas en BD, *previews* en listados y endpoint `/trace` | ✅ mergeado · contrato 0.1.4 | #25/#26, app-devtools#81/#82 |
| Fase 1: catálogo, jueces por proveedor, trazas enriquecidas, health, CORS | ✅ mergeado · contrato 0.2.0 publicado | #29/#30, app-devtools#83/#84 |
| Migraciones versionadas con Alembic | ✅ mergeado | #31/#32 |
| Corrección de routing para modelos tras LiteLLM gateway | ✅ mergeado | #34/#35 |
| `local-stack` (Dockerfile, compose raíz, seed, Makefile) | ✅ mergeado | #33/#38 |
| Contrato 0.3.0 (Fase 2): scorecards, catálogo, resultados por métrica, juez opcional, JSONL | ✅ mergeado · `avh-evalscore-api-v0.3.0` publicado · toolkit v0.3.1 | app-devtools#85/#86, #44 |
| Fase 2 · `back-scorecards`: scorecards multimétrica, catálogo de 24 métricas, resultados por métrica, migración `0002` | ✅ mergeado | #45/#47 |
| Fase 2 · `back-cases-extended`: variables, contextos, expectedTools, tags, import/export JSONL, migración `0003` | ✅ mergeado · backend `v0.3.0` publicado | #46/#48 |
| Contrato 0.4.0 (Fase 3): toolset simulado, parámetros del target, eficiencia, familia AGENT y `decisionAudit` | 🔎 PR abierta, pendiente de merge y release | app-devtools#87/#88 |
| Fase 3 · `back-agent-loop-mocks` + `back-efficiency`: bucle agente con tools simuladas e informe de eficiencia | 🔎 PR draft, a mergear junto con la siguiente | #53/#55 |
| Fase 3 · `back-orchestration`: 10 métricas agénticas DeepEval + `DECISION_QUALITY` con auditoría por decisión | 🔎 PR draft apilada sobre #55 | #54/#56 |

Ya disponible en `main` (no repetir en fases posteriores):
- Un puerto y un caso de uso por fichero (`application/ports/input/**`, `application/use_cases/**`).
- Modo de identidad simulada para desarrollo: `AUTH_MOCK_ENABLED` + `AUTH_MOCK_SUBJECT`.
- Cada intento tiene `status PASSED|FAILED|ERROR`, `errorCode` y `errorMessage`. Un fallo del
  target o del juez se guarda como `ERROR` y el run termina `COMPLETED` con
  `summary {total, passed, failed, errored}`; `FAILED` queda para fallos de configuración o
  infraestructura. Los casos se ejecutan en un `asyncio.TaskGroup`.
- Trazas y salidas sin truncar a 50.000 caracteres (límite de seguridad configurable
  `TRACE_MAX_FIELD_CHARS`, 1.000.000 por defecto), *previews* de 5.000 caracteres con
  `truncated`/`outputTruncated` en los listados y
  `GET /v1/evaluation-runs/{runId}/results/{resultId}/trace` con el contenido completo.
  Una traza admite como máximo 1.000 pasos.

## 1. Problema y enfoque

`avh-evalscore` ya tiene una base hexagonal sólida (FastAPI + Opyoid + SQLAlchemy async + worker
en PostgreSQL, contrato-first con `openapi-contract-toolkit`, puertos en `application/ports/`,
casos de uso en `application/use_cases/`). Sin embargo, hoy solo evalúa **una métrica DeepEval por
suite** (`G_EVAL`, `ANSWER_RELEVANCY`, `TOXICITY`), acopla el LLM juez de DeepEval a LiteLLM y el
target `LITELLM` no conoce prompt de sistema, tools ni parámetros. DeepEval 4.3.2 (instalado)
ofrece +60 métricas (agénticas, conversacionales, seguridad), `ArenaGEval`, `PromptOptimizer`
(GEPA/MIPROv2/COPRO/SIMBA), `ConversationSimulator` y `Synthesizer`, casi sin aprovechar.

**Objetivo**: convertir evalscore en una plataforma de evaluación de LLMs/agentes, 100% open
source, que responda a cuatro preguntas:

1. **¿Es buena la respuesta?** → *Scorecards*: varias métricas por suite.
2. **¿Es eficiente?** → informe de eficiencia determinista (llamadas, tools, tokens, coste,
   latencia, loops, redundancias) + `StepEfficiency`.
3. **¿Decide bien como orquestador?** → métricas agénticas + **auditoría de cada decisión**.
4. **¿Qué prompt/modelo es mejor?** → **Experimentos** (variantes × dataset) con ranking
   estadístico, Elo por pares (ArenaGEval), frontera de Pareto calidad/coste/latencia y
   **optimizador de prompts** que propone variantes nuevas a partir de los fallos.

Y un **frontend nuevo** (React + Vite, sin AMIGA/Inditex), elegante y rápido, que funcione en
local con `docker compose` y sea desplegable.

## 2. Respuestas a tus preguntas

### ¿Cómo se consumen hoy las trazas?
Evalscore **no lee trazas de ningún sitio**: las **genera él mismo porque es quien ejecuta el
target** (modo activo):
- `LITELLM`: llama a `litellm.acompletion` contra el gateway y guarda petición/respuesta completas
  como paso `MODEL` → **sin truncado** (es su propia llamada). Falta: tokens/coste/tool calls
  estructurados.
- `AILLM_RUNTIME`: evalscore ejecuta el bucle `tools/list → chat → tools/call` y registra cada
  paso `MODEL`/`TOOL`/`AGENT`.
- `HTTP`: el sistema evaluado devuelve su propio sobre de traza.
- ✅ Resuelto en el contrato 0.1.4: las trazas se guardaban recortadas a 50.000 caracteres (y las
  de targets `HTTP` sin recortar rompían los listados). Ahora se guardan completas, los listados
  devuelven *previews* y existe un endpoint con la traza completa.

Decisión: **seguimos en modo activo** (no tocamos el gateway corporativo). Añadimos además un
**endpoint de importación de trazas** compatible con el `StandardLoggingPayload` de LiteLLM
(verificado: los callbacks reciben el payload **completo**; el truncado
`MAX_STRING_LENGTH_PROMPT_IN_DB=2048` solo afecta a los *spend logs* en BD y a stdout). Así, el
día que se quiera, basta con configurar `callbacks: ["generic_api"]` +
`GENERIC_LOGGER_ENDPOINT=<evalscore>/v1/traces` en el gateway, sin código adicional.

### ¿Qué pasa si los prompts dependen del gateway?
LiteLLM proxy ya tiene un registro de prompts versionados (`/prompts`, `/prompts/{id}/versions`,
`/prompts/test`) y acepta `prompt_id`, `prompt_version` y `prompt_variables` en cada llamada (con
integraciones dotprompt/Langfuse).
- ✅ Ventajas: única fuente de verdad (se evalúa exactamente el prompt de producción), sin
  duplicar, y alineado con Langfuse en el futuro.
- ❌ Inconvenientes: escribir prompts suele requerir permisos de admin del gateway corporativo;
  muchas apps no usan ese registro (prompts en código); las variantes del optimizador serían
  borradores que no deben ir al gateway; dependemos de la versión/feature de LiteLLM (API
  reciente y cambiante).
- **Propuesta (híbrida)**: puerto `PromptSourcePort` con dos adaptadores:
  - `LOCAL`: registro propio en evalscore (borradores, variantes del optimizador, prompts que
    viven en código).
  - `LITELLM`: **solo lectura** de `prompt_id@version` del gateway.
  - En el futuro, `LANGFUSE`.
  - Cada variante referencia `{source, id, version}`; al iniciar el run se **resuelve y se
    congela una copia** (snapshot) para que sea reproducible.

## 3. Decisiones confirmadas
- Captura: modo activo + endpoint de importación compatible con `generic_api` (sin tocar el
  gateway de entrada).
- Alcance: respuesta, eficiencia, orquestación, experimentos, optimizador, fiabilidad y
  calibración, CI gating, importación de trazas. **Fuera**: evaluación online con muestreo,
  explorador de producción, Synthesizer/simulador (fases futuras; el diseño no las bloquea).
- `AILLM_RUNTIME` se mantiene.
- El proveedor del **juez** es seleccionable por perfil (`LITELLM`, `OPENAI`, `AZURE_OPENAI`,
  `OLLAMA` inicialmente); DeepEval depende de un modelo juez neutral, nunca de `LiteLLMModel`
  directamente. LiteLLM se conserva como un proveedor y como target, no como dependencia
  obligatoria del motor de métricas.
- Tools: **mocks** (respuestas fijas) en el target `LITELLM` + tools reales vía `AILLM_RUNTIME`/`HTTP`.
- Front: React 19 + Vite + TS en `avh-evalscore/web` (monorepo), OIDC PKCE + modo dev sin auth.
- Git: una issue y una rama por cambio; PR enlazada a su issue; el merge lo hace el propietario.
  Cada cambio de contrato va primero en `app-devtools` (PR → merge → release) y después se
  consume en `code/` con `contract-update` + `generate-source`.
- Un run `COMPLETED` puede contener intentos `ERROR`: cualquier veredicto agregado (pass rate,
  `GatePolicy`, leaderboard) debe tratarlos explícitamente (excluidos y contados aparte, o como
  fallo según política).

## 4. Diseño técnico

### 4.1 Dominio (nuevos conceptos / cambios)
- **Scorecard**: `Evaluation.evaluator` (una métrica) → `Evaluation.scorecard`:
  `judge? {profile, model}` + `metrics: [MetricSpec {id, kind, threshold, weight, params}]`
  (1–100 métricas, `id` único). El juez es opcional: el dominio exige juez (`ValidationError`
  → 422) si alguna métrica tiene `requiresJudge` en el catálogo, al crear y al actualizar la
  evaluación. Un scorecard solo determinista (`EXACT_MATCH`, `PATTERN_MATCH`) no necesita
  credenciales de LLM, no comprueba disponibilidad del juez y reporta uso del juez a cero. `profile`
  referencia configuración de entorno y secretos y define el proveedor (`LITELLM`, `OPENAI`,
  `AZURE_OPENAI`, `OLLAMA`); no hay campo `provider` en el contrato para evitar
  contradicciones. `params` según el tipo: `criteria`/`evaluationSteps` (GEval),
  `jsonSchema`, `allowedTools`/`deniedTools`, `pattern`… Validación por tipo en el dominio.
  DAG queda fuera de la Fase 2.
- **Catálogo de métricas** (`MetricKind`), agrupadas por familia:
  - Respuesta: `G_EVAL`, `ANSWER_RELEVANCY`, `FAITHFULNESS`, `HALLUCINATION`,
    `CONTEXTUAL_*`, `SUMMARIZATION`, `PROMPT_ALIGNMENT`, `JSON_CORRECTNESS`, `EXACT_MATCH`,
    `PATTERN_MATCH`.
  - Seguridad: `TOXICITY`, `BIAS`, `PII_LEAKAGE`, `MISUSE`, `ROLE_VIOLATION`, `NON_ADVICE`.
  - Conversación: `CONVERSATIONAL_G_EVAL`, `KNOWLEDGE_RETENTION`, `ROLE_ADHERENCE`,
    `CONVERSATION_COMPLETENESS`, `TURN_RELEVANCY`, `TOPIC_ADHERENCE`.
  - Agente: `TASK_COMPLETION`, `TOOL_CORRECTNESS`, `ARGUMENT_CORRECTNESS`, `TOOL_PERMISSION`,
    `TOOL_USE`, `PLAN_QUALITY`, `PLAN_ADHERENCE`, `STEP_EFFICIENCY`, `GOAL_ACCURACY`,
    `AGENT_LOOP_DETECTION`. `MCP_USE` queda aplazada hasta que el target admita servidores
    MCP. Todas exigen traza del target: sin ella la métrica termina en error.
  - Propias: `DECISION_QUALITY` (auditoría paso a paso: el juez emite un veredicto por cada
    decisión del modelo y el score es la media de pesos OPTIMAL 1, ACCEPTABLE 0,7,
    SUBOPTIMAL 0,3, WRONG 0). La validación determinista de
    trayectoria permanece como condición obligatoria adicional, no como métrica
    ponderada.
- **TraceStep enriquecido**: `id`/`parentId` (jerarquía), `usage {promptTokens,
  completionTokens, cachedTokens, costUsd}`, `latencyMs`, `ttftMs`, `toolCalls [{id, name,
  arguments}]`, `status/error`. *(Hecho en 0.1.4: contenido completo en BD, previews con
  `truncated` y endpoint `/trace`. Pendiente: el resto de campos de esta lista.)*
- **EvaluationCase**: añade `variables` (para plantillas de prompt), `context` /
  `retrievalContext` (faithfulness/RAG), `expectedTools [{name, arguments?}]` (generaliza
  `TrajectoryStepExpectation` con argumentos opcionales), `tags`. Importación/exportación masiva
  exclusivamente en JSONL.
- **Target**: `LITELLM` añade `prompt: PromptRef?`, `parameters {temperature, maxTokens, topP,
  seed…}`, `toolset: SimulatedTool[]` (JSON schema + respuestas fijas por coincidencia de argumentos,
  más una respuesta por defecto), `maxAgentTurns`. El invoker ejecuta un bucle agente con las
  tools simuladas → orquestación evaluable de forma determinista y sin efectos secundarios.
- **EvaluationResult** (ya tiene `status`, `errorCode`, `errorMessage` y `outputTruncated`) →
  `metricScores [{metricId, kind, score, passed, reasoning, judgeTrace, judgeCostUsd, error?}]`
  (cualquier error de métrica deja el intento en `ERROR` con score agregado nulo, pero se
  conservan los resultados y trazas del resto de métricas),
  `efficiency {modelCalls, toolCalls, redundantToolCalls, loopsDetected, totalTokens, costUsd,
  latencyMs, ttftMs}` y un `score` agregado ponderado. La auditoría
  `decisionAudit [{stepId, availableTools, chosenAction, verdict
  OPTIMAL|ACCEPTABLE|SUBOPTIMAL|WRONG, betterAlternative, reason}]` vive en el
  `metricScore` de `DECISION_QUALITY` (como máximo 1.000 entradas), no en el resultado.
- **Prompt / PromptVersion** (registro LOCAL): plantilla de mensajes con `{{variables}}`,
  `origin MANUAL|OPTIMIZER|IMPORTED`, notas, autor (`sub` del JWT). `PromptRef {source
  LOCAL|LITELLM, id, version}`.
- **Experiment**: `evaluationId` (dataset = sus casos) + `variants [{name, target}]` +
  `repetitions` + `baselineVariant` + `arena: bool`. Lanza un run por variante (reutiliza el
  worker) y calcula un **Leaderboard**:
  - Por variante: media por métrica con IC95% (bootstrap), pass rate, pass@k / pass^k, coste,
    latencia p50/p95, Elo/Bradley-Terry (ArenaGEval por caso) y pertenencia a la frontera de
    Pareto.
  - Significancia pareada frente al baseline (bootstrap pareado).
  - Matriz de confusión de selección de tools (esperada vs elegida).
- **RunComparison / Baseline / GatePolicy**: marcar un run como baseline de la suite y comparar
  cualquier run (deltas por métrica y caso, regresiones). La política (`minPassRate`,
  `maxScoreDrop`, `maxCostIncrease`, métricas obligatorias) devuelve un veredicto `PASS|FAIL`.
- **Annotation**: etiqueta humana por resultado/métrica (pass/fail o score + comentario).
  **Calibration** por métrica: kappa de Cohen, correlación de Spearman, matriz de confusión
  juez-humano y **umbral sugerido** que maximiza el acuerdo.
- **PromptOptimization** (job asíncrono): suite + métricas + `PromptRef` base → DeepEval
  `PromptOptimizer` (GEPA por defecto) con el juez resuelto desde su `JudgeRef`, alimentado con
  los casos fallidos → N candidatos guardados como `PromptVersion origin=OPTIMIZER` → "crear
  experimento baseline vs candidatos" en un clic.
- **ImportedTrace**: `POST /v1/traces` acepta un array de `StandardLoggingPayload` (formato
  `generic_api`) o una traza normalizada; agrupa por `trace_id`/`session_id`. Se puede evaluar
  con una scorecard sin invocar ningún target (`POST /v1/evaluations/{id}/trace-runs`).
  Autenticación: JWT o API key de ingesta (cabecera configurable, compatible con
  `GENERIC_LOGGER_HEADERS`).

### 4.2 Aplicación / puertos (siguiendo test-service-back)
- Puertos de entrada `XxxPort` en `application/ports/` (uno por caso de uso), implementaciones
  en `application/use_cases/`.
- Nuevos puertos de salida: `PromptSourcePort` (+ resolver por `source`),
  `MetricEnginePort.evaluate(testCase, metrics) -> list[MetricScore]`, `ArenaJudgePort`,
  `PromptOptimizerPort`, `JudgeAvailabilityPort`, `ExperimentRepositoryPort`, `PromptRepositoryPort`,
  `AnnotationRepositoryPort`, `TraceRepositoryPort`, `ModelCatalogPort` (resuelto por proveedor)
  y `PricingPort` (adaptador LiteLLM inicial, ampliable por proveedor).
- La lógica determinista (eficiencia, trayectoria, estadísticos, Pareto, Elo, kappa, gate) vive
  en dominio/aplicación, en Python puro y testeable sin LLM.
- La división de puertos y casos de uso por fichero ya está hecha; los recursos nuevos siguen
  el mismo patrón.

### 4.3 Infraestructura
- `DeepEvalMetricEngineAdapter`: traduce traza → `LLMTestCase` / `ConversationalTestCase`
  (`tools_called`, `expected_tools`, `token_cost`, `completion_time`, `retrieval_context`),
  obtiene el juez mediante el colaborador interno `JudgeModelResolver` y construye el *trace dict* que piden las
  métricas con `requires_trace` (StepEfficiency, PlanQuality/Adherence). ⚠️ Usa el atributo
  privado `_trace_dict`: queda aislado en el adaptador, con tests de contrato y versión de
  deepeval fijada a una minor (hecho: `>=4.3.2,<4.4`; subir de minor es un cambio explícito
  con revisión de semántica, p. ej. 4.3 invirtió `ToxicityMetric`).
- `JudgeModelResolverAdapter`: selecciona un adaptador de juez por el proveedor del perfil.
  `LiteLLMJudgeModelAdapter`, `OpenAIJudgeModelAdapter`, `AzureOpenAIJudgeModelAdapter` y
  `OllamaJudgeModelAdapter` implementan `DeepEvalBaseLLM` y emiten una `judgeTrace` saneada con
  el mismo formato neutral. Cada proveedor aporta su comprobación de disponibilidad y catálogo
  de modelos; no se presupone `GET /v1/models` ni el protocolo LiteLLM.
- `DecisionQualityMetric`: métrica propia (subclase de `BaseMetric` de DeepEval) que juzga cada
  paso `MODEL` con tool calls o respuesta final.
- `LiteLLMTargetInvoker` → bucle agente con tools simuladas, `prompt_id/prompt_variables` cuando
  `source=LITELLM`, y captura de `usage`/coste/latencia/TTFT.
- `LiteLLMPromptSourceAdapter` (lectura de `/prompts/...`), `LocalPromptSourceAdapter`.
- Persistencia: JSONB para trazas y puntuaciones. El esquema se gestiona con migraciones Alembic
  (`code/migrations/`, revisión base `0001`), aplicadas con `make migrate` o un job de despliegue;
  la app no migra en runtime. Cada cambio de esquema (p. ej. `evaluator` → `scorecard`) es una
  revisión nueva con `upgrade`/`downgrade`; nunca se edita una aplicada. Un test de integración
  y `alembic check` detectan desviaciones entre el ORM y las migraciones.
- Listados de resultados: hoy se cargan las trazas JSONB completas y se recortan en el mapper
  REST. Si las trazas crecen, recortar en SQL o diferir columnas en los listados.
- REST: controladores por recurso + mappers explícitos (patrón actual).
- Transversal: identidad simulada en dev (ya existe como `AUTH_MOCK_ENABLED`; el front envía
  cualquier Bearer), CORS configurable, `/health/live` y `/health/ready`, logs JSON
  estructurados.

### 4.4 Contrato OpenAPI (`app-devtools/apis/avh-evalscore/rest`)
- Releases ya publicadas: 0.1.3 (intentos `ERROR` y `summary`) y 0.1.4 (trazas completas,
  *previews* y `/trace`).
- Una release de contrato por fase (0.2.0, 0.3.0…), publicada **solo junto con su
  implementación** para que nunca haya una versión que el backend no cumpla. Por eso
  `scorecard` (breaking, aún pre-1.0) va en 0.3.0 con `back-scorecards`, no en 0.2.0. Se respetan RFC 7807, paginación
  offset/limit/sortBy/order y la estructura `v1/components` + `v1/services`.
- Recursos nuevos (resumen):
  - `GET /v1/catalog/metrics` y `GET /v1/catalog/profiles` (perfiles y modelos disponibles).
  - ~~`GET /v1/evaluation-runs/{id}/results/{resultId}/trace`~~ (hecho en 0.1.4).
  - `POST /v1/evaluations/{id}/cases:import` y `GET /v1/evaluations/{id}/cases:export`.
  - `/v1/prompts`, `/v1/prompts/{id}/versions`.
  - `/v1/experiments`, `/v1/experiments/{id}/leaderboard`.
  - `/v1/evaluation-runs/{id}/comparison?baseline=`, `PUT /v1/evaluations/{id}/baseline`,
    `/v1/evaluations/{id}/gate-policy`.
  - `/v1/evaluation-runs/{id}/results/{resultId}/annotations/{metricId}`,
    `/v1/evaluation-runs/{id}/reliability?k=`, `/v1/evaluation-runs/{id}/calibration`,
    `/v1/evaluations/{id}/calibration`.
  - `/v1/prompt-optimizations`.
  - `/v1/traces`, `/v1/evaluations/{id}/trace-runs`.
- Flujo por fase: PR contrato → release → `contract-sync` + `generate-source` en `code/` →
  implementación → front.

### 4.5 Frontend (`avh-evalscore/web`)
- **Stack**: React 19, Vite, TypeScript strict, pnpm.
  - Datos y navegación: TanStack Router (rutas tipadas, file-based), TanStack Query, TanStack
    Table.
  - UI: Tailwind CSS v4 + shadcn/ui (Radix) + lucide, modo claro/oscuro.
  - Gráficas: Recharts.
  - Formularios: react-hook-form + zod.
  - Editores JSON/prompt: CodeMirror 6 (carga diferida).
  - Cliente API: **orval** (hooks de React Query + zod) generado desde la release del contrato,
    con un script `contract:sync` que comprueba el sha256 (mismo modelo que el backend).
  - Auth: `oidc-client-ts` + `react-oidc-context`.
  - Config en runtime (`/config.json`): la misma imagen sirve para cualquier entorno.
  - Calidad: Biome (lint + format), Vitest + Testing Library + MSW, Playwright (smoke e2e).
- **Pantallas**:
  - **Dashboard**: últimos runs, tendencia de pass rate, coste del periodo.
  - **Suites**: lista y detalle.
    - Casos: tabla, editor e importación/exportación JSONL.
    - **Editor de scorecard**: selector de métricas con descripción y parámetros, todo desde
      `/catalog`.
    - Historial de runs con tendencia y baseline.
  - **Run**:
    - KPIs: pass rate, métricas, coste, latencia, pass^k.
    - Tabla de resultados filtrable.
    - Panel lateral por resultado: salida vs esperada (diff), puntuaciones con razones,
      **visor de traza** (waterfall MODEL/TOOL/AGENT con tokens/coste/latencia y JSON
      completo), **auditoría de decisiones** superpuesta en el timeline y anotación humana
      (👍/👎 o score).
  - **Comparar runs**: deltas, regresiones y veredicto del gate.
  - **Experimentos**:
    - Asistente: suite + variantes (prompt × modelo × parámetros).
    - Leaderboard con IC, scatter de **Pareto** calidad/coste (burbuja = latencia), Elo,
      heatmap variante × caso y matriz de confusión de tools.
  - **Prompts**: registro LOCAL + navegación de LiteLLM (solo lectura), versiones con diff y
    jobs del optimizador → candidatos → "crear experimento".
  - **Calibración**: acuerdo juez-humano por métrica y umbral sugerido.
  - **Trazas importadas**: lista mínima y "evaluar con scorecard".
- **Despliegue**: build estático servido por `nginx-unprivileged`.

### 4.6 Ejecución local y despliegue
- El stack local de backend (issue #33) se ejecuta desde la raíz con `make up`; incluye
  PostgreSQL, migración one-shot con Alembic y API. `make demo` añade Ollama, descarga el modelo
  configurado y espera a que LiteLLM publique su catálogo; `make seed` ejecuta los casos en serie
  para reducir el consumo local, permite hasta 900 s por intento del juez y
  espera hasta 3600 s al run; comprueba el run, el uso y las trazas de target y juez.
  La demo limita las respuestas del target a 512 tokens y las del juez a 1024 por llamada;
  las preguntas del seed piden una frase para reducir la complejidad del JSON del juez local.
  Los puertos
  publicados se limitan a loopback por defecto porque la identidad mock solo es apropiada para
  desarrollo.
- `code/Dockerfile` usa un build multi-stage con uv y ejecuta la imagen como usuario no root.
  La imagen CI se construye en el workflow backend. Se excluyen del runtime las herramientas de
  pytest que DeepEval declara como dependencias, pero que no se importan en la ruta de ejecución del
  servicio.
- LiteLLM usa una base `litellm` independiente en el PostgreSQL existente para su UI de
  administración; un job crea esa base si no existe y LiteLLM aplica sus migraciones. La demo
  guarda prompts y respuestas de las nuevas llamadas para inspeccionarlos localmente; no deben
  enviarse datos sensibles. Estas llamadas no incluyen al juez, que conecta directamente a Ollama.
- Validación de #38: 433 tests unitarios y build de imagen correctos. Una repetición sin
  límites de generación agotó los 3600 s de espera y terminó con timeouts de juez y target;
  Ollama llegó a generar 40960 tokens en una llamada. Tras limitar la generación y pedir
  respuestas concisas, tres ejecuciones consecutivas completaron los nueve casos sin errores
  de ejecución, en aproximadamente 21, 16 y 20 s por run, con trazas de target y juez.
  Un fallo de puntuación sigue siendo un resultado válido; un JSON truncado o un timeout
  sigue siendo un error y hace fallar el seed. Estos ajustes estabilizan la demo pequeña,
  no garantizan la calidad del juez de 1.5B para cualquier entrada.
- `code/resources/compose` conserva el Compose de PostgreSQL para el flujo de desarrollo Python
  backend. `make down` detiene el stack raíz; `make clean` borra además sus volúmenes.
- W1 incorpora `web/Dockerfile` (Nginx sin privilegios), el perfil Compose `web` con
  `make web` y CI web (lint, typecheck, tests, navegador y build de imagen).
  Sigue pendiente publicar imágenes a GHCR.
- **CI gating**: CLI `evalscore gate --evaluation <id> [--prompt-ref …] --wait` (entrypoint en
  el paquete) que lanza el run, espera y sale con código ≠0 si el gate falla. Se acompaña de un
  ejemplo de GitHub Action.

Estado de cierre de la fase 5 (2026-12-27): la comparación de runs, baseline y GatePolicy están
conectados en DI y REST. Los endpoints cubren `PUT`/`DELETE` de baseline y policy, comparación
pareada bootstrap y veredicto determinista (`PASS`/`FAIL`) con checks `PASSED`/`FAILED`/`SKIPPED`.
Los intentos `ERROR` respetan `FAIL` o `EXCLUDE`; los runs no completados responden 409. La
persistencia añade la migración `0006` y pruebas de ORM/migración, rollback y reclamación
concurrente de arenas. La revisión posterior corrigió la recuperación de arenas abandonadas
(lease de 15 minutos, ejecución limitada a 14 minutos y escrituras condicionadas al claim),
la cancelación del worker y las llamadas a tools cuando no se esperaba ninguna.
Las respuestas HTTP se validan contra el contrato OpenAPI original, incluyendo omisión de
campos no-nullable y conservación de los nulls permitidos. El toolkit incorpora pruebas HTTP
reales para UUID y patrones, y CI en Python 3.12 y 3.14 (`openapi-contract-toolkit#22`, issues
#21 y #23). El backend fija su commit en el lockfile y versiona el bundle 0.6.0 con SHA-256;
la generación es reproducible sin publicar releases ni editar archivos generados a mano.
PRs de revisión: backend #61/#62, contrato app-devtools#94 y toolkit #22. El contrato
`avh-evalscore-api-v0.6.0` ya está publicado y el backend lo sincroniza desde el artifact
inmutable con SHA-256; la generación sigue siendo reproducible sin editar archivos generados.

## 5. Fases y todos (seguimiento en SQL)

| Fase | Todo id | Resumen | Estado |
|---|---|---|---|
| 0 | `close-gh12` | Verificar, commitear y mergear el dominio de GH-12 | ✅ |
| — | `errored-attempts` | Intentos `ERROR`, `summary`, `TaskGroup` (contrato 0.1.3) | ✅ |
| — | `pin-deepeval` | `deepeval>=4.3.2,<4.4` | ✅ |
| — | `full-traces` | Trazas completas, previews y `/trace` (contrato 0.1.4) | ✅ |
| 1 | `contract-v020` | Contrato 0.2.0: catálogo de métricas y perfiles, traza enriquecida (usage, coste, latencia, TTFT, toolCalls, jerarquía), health | ✅ publicado |
| 1 | `back-foundations` | CORS, health, perfiles discriminados de juez, `JudgeModelResolver` + probes/catálogo por proveedor | ✅ #30 |
| 1 | `back-trace-enrichment` | Usage/coste/latencia/TTFT/toolCalls/jerarquía en trazas | ✅ #30 |
| 1 | `local-stack` | Dockerfiles, compose raíz, seed y Makefile raíz | ✅ #33/#38 |
| 1 | `db-migrations` | Migraciones versionadas *forward-only* con Alembic | ✅ #31/#32 |
| 2 | `contract-v030` | Contrato 0.3.0: scorecards, casos ampliados, import/export | ✅ publicado (app-devtools#86) |
| 2 | `back-scorecards` | Multimétrica, catálogo DeepEval de respuesta/seguridad/conversación, métricas deterministas, juez opcional (422 si una métrica `requiresJudge` no lo tiene), coste del juez | ✅ #45/#47 |
| 2 | `back-cases-extended` | variables, context, expectedTools, tags, import/export JSONL | ✅ #46/#48 |
| 3 | `contract-v040` | Contrato 0.4.0: toolset simulado, parámetros, eficiencia y auditoría de decisiones | 🔎 app-devtools#88 |
| 3 | `back-agent-loop-mocks` | Bucle agente en el target LITELLM con tools simuladas | 🔎 #55 |
| 3 | `back-efficiency` | Informe de eficiencia determinista + loops y redundancias | 🔎 #55 |
| 3 | `back-orchestration` | Métricas agénticas DeepEval (trace dict) + `DecisionQualityMetric` | 🔎 #56 |
| 4 | `contract-v050` + `back-prompts` | Registro de prompts LOCAL + adaptador LiteLLM solo lectura + snapshot en el run | ✅ contrato app-devtools#92 + backend #58 |
| 5 | `contract-v060` + `back-experiments` | Experimentos, leaderboard (IC, pass@k, Pareto, Elo con ArenaGEval, significancia), confusión de tools | ✅ contrato app-devtools#94 publicado + backend #61 |
| 5 | `back-comparison-gate` | Baseline, comparación de runs, GatePolicy (incluida la política para intentos `ERROR`) | ✅ implementación y regresiones completas en backend #62 |
| 6 | `contract-v070` + `back-reliability` | pass@k/pass^k, anotaciones, calibración y umbral sugerido | ✅ implementada y validada; contrato app-devtools#96, backend #66, pendientes de revisión/merge |
| 7 | `ci-gating-cli` | CLI `evalscore gate` + ejemplo de GitHub Action | ✅ implementada y validada; backend #68 sobre #66, contrato app-devtools#98 sobre #96; pendientes de revisión/merge |
| 8 | `contract-v080` + `back-optimizer` | Jobs de PromptOptimizer (GEPA) → candidatos → experimento | ✅ implementación y demo verificadas; contrato app-devtools#100, backend #70 sobre fase 7; 1.278 tests pasan y cobertura 98,35% |
| 9 | `contract-v090` + `back-trace-import` | `POST /v1/traces` (StandardLoggingPayload) + trace-runs | ✅ implementada y validada; contrato app-devtools#102, backend #72; pendientes de revisión/merge |
| W1 | `web-scaffold` | Stack, layout, tema, auth OIDC/dev, config runtime, cliente orval, Docker, CI | ✅ implementada y validada; issue #73, rama `feature/GH-73-web-foundation`; pendiente de revisión/merge |
| W2 | `web-evaluations` | Suites, casos, editor de scorecard, runs, resultados (estado `ERROR` y `summary`), visor de traza (previews + `/trace`) y auditoría | ✅ implementada y validada; issue #75, rama `feature/GH-75-web-evaluations`; pendiente de revisión/merge |
| W3 | `web-experiments` | Experimentos, leaderboard, Pareto, Elo, heatmap y comparación de runs | ✅ implementada y validada; issue #78, rama `feature/GH-78-web-experiments` dependiente de W2; pendiente de revisión/merge |
| W4 | `web-prompts` | Registro, diff de versiones y optimizador | ✅ implementada y validada; issue #80, PR #81, rama `feature/GH-80-web-prompts` dependiente de W3; pendiente de revisión/merge |
| W5 | `web-reliability` | Anotación y calibración | ✅ implementada y validada; issue #82, rama `feature/GH-82-web-reliability` dependiente de W4; pendiente de revisión/merge |
| W6 | `web-traces` | Trazas importadas + evaluar | ✅ implementada y validada; issue #84, rama `feature/GH-84-web-traces` dependiente de W5; pendiente de revisión/merge |
| — | `docs` | READMEs (raíz, code, web, contrato) y guía de uso | ✅ redactada y comprobada; issue #86, rama `docs/GH-86-user-guide` dependiente de W6; contrato app-devtools#103; pendiente de revisión/merge |

El frontend avanza en paralelo a cada fase backend una vez publicada su release de contrato.

W1 (2026-12-29): frontend en el mismo repositorio, cliente generado desde el contrato
oficial 0.9.0 con SHA-256 verificado, resumen con datos reales, evaluaciones paginadas
y catálogo de métricas filtrable. Pasan 18 pruebas unitarias/de componentes y 16 pruebas
de navegador (Chromium escritorio/móvil), además de lint, TypeScript strict y build.
Imagen Nginx construida y probada contra la API local: 30 evaluaciones y 35 métricas,
sin errores de consola ni desbordamiento de página en móvil. Configuración OIDC y
sesión/cierre de sesión comprobadas con fixtures; la integración con un proveedor OIDC
real requiere configurar su issuer y cliente. Los componentes de formularios/tablas
avanzadas, gráficos y editores se incorporarán con las pantallas W2–W6; W1 no implementa
la creación ni ejecución de evaluaciones. [Guía del frontend](../web/README.md).

W2 (2026-12-29): creación/edición de suites y scorecards con catálogo, casos de los
tres tipos, importación/exportación JSONL validada, ejecución de suite/caso, cancelación,
polling, historial, baseline, pass@k/pass^k y resultados filtrables. Visor de evidencia
con traza completa, waterfall y auditoría; valores desconocidos y errores diferenciados.
Pasan 34 tests unitarios y 24 pruebas de navegador escritorio/móvil, lint, tipos y build.
Generación reproducible sin cambios en el cliente oficial 0.9.0. Demo real con API,
PostgreSQL, LiteLLM y modelo local: edición, roundtrip JSONL, dos intentos completados
sin errores técnicos, baseline configurado/eliminado, trazas e interfaz móvil.
La referencia esperada se etiqueta como caso actual, no como snapshot inmutable.
El script opt-in `WEB_SMOKE_WRITE=1 pnpm test:live` conserva los datos sintéticos.

W3 (2026-12-29): asistente de experimentos con selección paginada de suite, variantes
con modelo/prompt/parámetros, baseline, repeticiones y arena opcional. Revisión del
número de ejecuciones antes de crear; progreso con polling. Leaderboard con IC,
pass@k/pass^k, Elo y origen SCORE/ARENA; gráfico Pareto calidad/coste/latencia,
heatmap paginado con carga completa de intentos y matriz de confusión de tools.
Comparaciones con baseline configurado o explícito, deltas, regresiones, significancia
y veredicto/checks del gate. Pasan 41 tests unitarios y 30 pruebas de navegador,
lint, tipos y build. Demo local real: dos variantes completadas sin errores técnicos,
leaderboard, heatmap, baseline y comparación con gate; escritorio y móvil.
Arena correcta/fallida, costes conocidos y confusión de herramientas tienen fixtures
deterministas de navegador. `WEB_SMOKE_WRITE=1 pnpm test:live:experiments` reproduce
el flujo real y conserva los datos. Contrato oficial 0.9.0, sin cambios de backend.

W4 (2026-12-30): registro LOCAL con creación, versiones inmutables paginadas,
contenido de la primera versión, procedencia y diff posicional de roles/contenido.
El editor parte de la versión seleccionada, mantiene identidad estable de mensajes,
valida límites y variables como el backend y bloquea envíos duplicados.
Catálogo LiteLLM por perfil en solo lectura, incluyendo disponibilidad y plantillas
no expuestas. Optimizador con preflight del run COMPLETED/LOCAL, selección de métricas,
iteraciones/candidatos/semilla, jobs paginados, progreso y errores. Inspección de
candidatos frente al baseline y creación de experimento con **todos** los candidatos
(comportamiento del contrato 0.9.0), repeticiones configurables y enlace al resultado.
Se corrige también W3: estadísticas ausentes no etiquetan un candidato como baseline.
Verificación: 44 tests unitarios y 44 pruebas de navegador escritorio/móvil, lint,
tipos y build. Demo local real completa: creación/versionado, catálogo remoto,
run de origen, GEPA, candidato persistido y experimento de dos variantes sin errores
técnicos. El candidato real quedó sin cambios, mostrado explícitamente; la prueba
no afirma una mejora de calidad. `WEB_SMOKE_WRITE=1 pnpm test:live:prompts` reproduce
el flujo, conserva datos y guarda capturas. No requiere cambios de contrato/backend.
PR #81 depende de #79; no se ha realizado ningún merge ni release.

W5 (2026-12-30): anotaciones humanas por intento/métrica desde el detalle de resultados
de runs COMPLETED. Alta, reemplazo y borrado con confirmación; etiqueta pass/fail y
score independientes, conservación de cero/false y validación de comentario/límites.
Los errores del juez pueden anotarse, pero quedan excluidos de calibración.
Vistas por run y evaluación con acuerdo, Cohen κ, Spearman ρ, matriz de confusión
(humano como referencia), pares/exclusiones y umbral sugerido solo informativo.
La vista agregada enumera runs compatibles y excluidos por estado/scorecard, sin
aplicar cambios automáticamente. Navegación desde suite/run y refresco tras anotaciones.
Verificación: 51 tests unitarios, 52 pruebas de navegador escritorio/móvil, lint,
tipos y build. Demo local real verificada: anotar, recargar, reemplazar por score-only,
consultar calibración, excluir el run al cambiar el scorecard de la suite sintética
y borrar la anotación. `WEB_SMOKE_WRITE=1 pnpm test:live:reliability` reproduce el flujo.
Las anotaciones de demo son sintéticas, no evidencia humana independiente.
Reutiliza contrato 0.9.0; no cambia backend/contrato ni publica releases.

W6 (2026-12-30): listado paginado de snapshots importados con filtros traceId/sessionId,
detalle de output, waterfall y JSON persistido. Importación de objeto normalizado o
batch StandardLoggingPayload con validación del contrato y límite de 5 MiB.
Selección de hasta 100 snapshots entre páginas/filtros, elección paginada de suite
y casos, validación de asociaciones únicas y revisión explícita antes de ejecutar.
Runs IMPORTED con un intento por caso, scorecard/evidencia fijados y enlaces a los
snapshots de origen. Se aclara que no se invoca el target, pero sí puede invocarse
el juez; evidencia fallida o sin texto final genera ERROR, no fallo de calidad.
Verificación: 54 tests unitarios, 58 pruebas de navegador escritorio/móvil, lint,
tipos y build. Demo local real sin llamadas a modelos: importación por UI,
deduplicación/reimportación normalizada, filtros, dos asociaciones y evaluación
EXACT_MATCH con target HTTP inexistente. Run COMPLETED con resultados PASSED/ERROR,
provenance conservada y repeticiones de la suite intactas. Comando reproducible:
`WEB_SMOKE_WRITE=1 pnpm test:live:traces`. Reutiliza contrato 0.9.0; sin cambios de
backend/contrato, merges ni releases.

Documentación (2026-12-30): [guía de uso](user-guide.md) de W1–W6, comandos de
arranque/verificación/demos y semántica de resultados, prompts, anotaciones y replay.
READMEs raíz/backend/web actualizados al contrato publicado 0.9.0; retiradas las
instrucciones transitorias que mantenían el selector en 0.6.0 con bundle local 0.8.0.
README del contrato actualizado en su propia rama desde main (app-devtools#103).
Enlaces relativos y correspondencia de comandos/scripts comprobados; solo documentación,
sin cambios de esquema, generación, merges ni releases.

## 6. Notas y riesgos
- **APIs privadas de DeepEval** (`_trace_dict`) → aisladas en el adaptador, con tests de
  contrato y deepeval fijado a una minor (4.3). La semántica de las métricas puede cambiar entre
  minors: todas puntúan 1 = aprobado y `threshold` es el mínimo, también `TOXICITY` desde 4.3.
- **Proveedores de juez**: cada uno normaliza respuestas y trazas a `judgeTrace`; los secretos
  viven únicamente en perfiles de entorno. Un proveedor no configurado o un modelo no visible
  falla en el preflight, antes de crear o ejecutar una suite.
- **Coste de los jueces**: se muestra el coste estimado antes de lanzar experimentos/arena (casos ×
  variantes × repeticiones × métricas) y se registra el coste real del juez.
- **Reproducibilidad**: snapshot del prompt resuelto, de la configuración y de la versión de las
  métricas en cada run.
- **Seguridad**: secretos solo en perfiles de entorno; redacción de credenciales en trazas (ya
  existe); `errorMessage` incluye el mensaje de la excepción del proveedor (recortado a 1.000
  caracteres): vigilar que ningún adaptador lance excepciones con secretos; API key de ingesta
  separada; límites de tamaño de payload en `/v1/traces` (y el límite de almacenamiento
  `TRACE_MAX_FIELD_CHARS`).
- **Esquema de BD**: migraciones Alembic *forward-only*; las revisiones que transformen datos
  (p. ej. `evaluator` → `scorecard`) deben migrar también las filas existentes.
- **Rendimiento**: el worker en proceso se mantiene; la concurrencia por run es configurable;
  los agregados de experimentos se calculan al terminar y se persisten.
- Mantener el estilo actual: sin código de empresa, tests unitarios por capa + integración
  opt-in en PostgreSQL, ruff, mutmut, Sonar.
- Futuro (fuera de alcance): evaluación online con muestreo, explorador de producción,
  Synthesizer/simulador de conversaciones, adaptador Langfuse (prompts y trazas), red teaming
  con deepteam.


### Verificación de fase 6 (2026-12-27)

- Contrato 0.7.0 local validado y generado con el toolkit, sin publicar release.
  La selección de release del TOML se mantiene en 0.6.0; el hash identifica el bundle local
  de app-devtools#96. Tras el merge, publicar 0.7.0 y actualizar selección/hash de release.
- Fiabilidad por run COMPLETED, con errores como fallos, media por caso y rechazo de k
  superior a los intentos disponibles. Anotaciones reemplazables por resultado/métrica
  mediante PUT/GET/DELETE; no alteran resultados ni scorecards.
- Cohen kappa, Spearman (rangos medios con empates), matriz de confusión y umbral que
  maximiza acuerdo en la muestra anotada. Valores indefinidos son null; anotaciones con
  solo score no inventan etiquetas. La sugerencia es orientativa, no una política automática.
- Calibración agregada por evaluación: solo runs anotados COMPLETED con scorecard igual
  al actual. Los snapshots incompatibles figuran en excludedRunIds y siguen consultables
  por run. Migración 0007, upserts atómicos y rollback de restricciones PostgreSQL.
- Demo real con Ollama/LiteLLM: run de seis intentos COMPLETED, cero ERROR, trazas de
  target/juez presentes; pass@1/pass@2, pass^k, anotaciones (sintéticas y etiquetadas como
  tales), reemplazo, borrado y calibración verificados. Gate PASS y experimento de dos
  variantes con leaderboard completados.
- Verificación conjunta: 1178 tests unitarios/integración pasan; cobertura global 98,26%.
  CI ejecuta toda la integración y Sonar incluye PostgreSQL en el informe de cobertura.
  No se ha mergeado ninguna rama ni publicado una release.


### Fase 7: CLI para CI (2026-12-27)

- Entry point `evalscore gate --evaluation UUID [--prompt-ref JSON] --wait`, instalado por
  el paquete. Usa EVALSCORE_API_URL/EVALSCORE_TOKEN; verifica que exista GatePolicy antes
  de ejecutar, espera con timeout/poll configurables y devuelve el veredicto REST en JSON.
- Códigos: 0 PASS (o solo encolado si se omite --wait), 1 FAIL/run fallido/cancelado,
  2 error de entrada/HTTP/transporte, 3 timeout, 130 interrupción. Un timeout/interrupción
  no cancela implícitamente el run durable. No imprime tokens ni cuerpos de error del API.
- POST de runs acepta un promptRef opcional LOCAL/LITELLM, fijado únicamente en el
  snapshot. La evaluación original no cambia; se preservan POST sin cuerpo o con {}.
  Los tests HTTP verifican versiones locales/remotas, referencias inválidas y targets
  incompatibles. Tests unitarios cubren PASS/FAIL, polling, timeout y errores.
- Ejemplo de workflow en docs/examples/evalscore-gate.yml con inputs pasados por variables
  de entorno y argumentos entrecomillados. YAML y sintaxis Bash comprobados.
- Suite conjunta de ambas fases: 1218 tests pasan, más un test posterior de URL inválida;
  cobertura conjunta medida del backend: 98,28%. Ruff y generación reproducible validados.
- seed_demo.py invoca el CLI instalado contra la API real y verifica que el nuevo run
  usa prompt v1 mientras la evaluación conserva v2. Un FAIL de calidad es válido si su
  código de salida es 1 y coincide con REST; los ERROR de ejecución siguen haciendo fallar
  la demo. Las etiquetas de calibración de demo son sintéticas, no evaluación humana.
- PRs dependientes: revisar/mergear fase 6 antes de fase 7 en cada repositorio. Los dos
  cambios de contrato componen una única 0.7.0 local; publicar la release tras ambos merges
  y actualizar selección/hash del TOML. No se ha hecho ningún merge ni release.


### Fase 8: optimización de prompts (2026-12-28)

- Contrato local 0.8.0 (app-devtools#99/#100), con POST/GET de jobs, detalle y creación
  de experimento baseline/candidatos. Generado con el toolkit sin publicar release;
  el selector del TOML sigue en 0.6.0 y el SHA-256 identifica el bundle revisado.
- Jobs a partir de un run COMPLETED con snapshot LOCAL, juez configurado y al menos
  dos casos distintos con métricas seleccionadas fallidas. Los errores técnicos por sí
  solos no son datos de entrenamiento. Se usa el snapshot, no la evaluación mutable.
- GEPA de DeepEval 4.3 reutiliza el target, las métricas ponderadas y el juez del scorecard
  para reflexión y mutación. Iteraciones 1–10, candidatos 1–5, semilla explícita y plazo
  de 30 minutos. Las propuestas que cambian las variables de plantilla se descartan;
  si ninguna alternativa válida sobrevive, se conserva la base con changedFromBase=false.
- Migración 0008: cola durable, claims con SKIP LOCKED, recuperación tras 31 minutos y
  comprobación de la fecha de claim antes de publicar. Job y versiones OPTIMIZER de un
  nuevo prompt LOCAL se completan atómicamente. No se modifica la evaluación ni el prompt base.
- El experimento reutiliza el dataset completo y scorecard originales, también los casos
  no seleccionados para entrenamiento. Es una comparación reproducible, no un holdout ni
  una promoción automática. Las referencias remotas deben importarse primero como mensajes LOCAL.
- Tests cubren GEPA real con proveedores deterministas, errores/timeout/cancelación,
  publicación atómica, rollback, concurrencia, recuperación, workers obsoletos,
  migración/ORM y respuestas HTTP validadas contra el contrato original.
- Demo completa real con Ollama/LiteLLM: fases 4–6 verificadas; fase 7 devuelve un FAIL
  de calidad con exit 1 coherente con REST y conserva la versión de la evaluación.
  Fase 8: tres fallos exact-match alimentan GEPA; job COMPLETED, candidato LOCAL OPTIMIZER
  y experimento con leaderboard completados sin ERROR. En esta ejecución GEPA conservó
  la base (changedFromBase=false); baseline y candidato tuvieron tres fallos de calidad.
  Esta comprobación valida el flujo, no afirma mejora del prompt.
- Verificación final del backend (#70): 1.278 tests unitarios e integración pasan,
  incluidas las pruebas PostgreSQL; cobertura global de líneas 98,35%. Ruff, construcción
  de imagen y generación reproducible del código validados.
- Orden de revisión/merge: fases 6 → 7 → 8 en ambos repositorios. Después se puede
  publicar directamente el contrato 0.8.0 y actualizar selector/hash del backend.
  No se ha realizado ningún merge ni release.

### Fase 9: ingesta de trazas y evaluación offline (2026-12-28)

- Contrato 0.9.0 en app-devtools#102, generado localmente con toolkit 0.4.0 y hash
  fijado en el TOML. El selector de release sigue en 0.8.0 hasta publicar el contrato.
- Ingesta atómica de trazas normalizadas o batches generic_api de chat completions,
  con máximo de 100 eventos y 5 MiB. Agrupación por traza/sesión dentro de cada batch,
  orden temporal y snapshots inmutables. Los reintentos idénticos se deduplican por
  contenido normalizado; batches posteriores no se concatenan automáticamente.
- Migración 0009, repositorio PostgreSQL, filtros por traceId/sessionId, paginación y
  detalle. Se conserva evidencia de mensajes, tools, errores, uso y costes; se descarta
  metadata desconocida del logging. JWT o clave configurable limitada a POST /v1/traces.
- Trace-runs enlaza casos existentes con snapshots importados y fija scorecard/dataset.
  Un intento por caso; no resuelve prompts ni comprueba/invoca el target. Las métricas
  con juez siguen necesitándolo. Errores externos o ausencia de respuesta final textual
  generan ERROR con evidencia conservada. Se reutilizan worker, cancelación, resultados,
  comparación, gates y fiabilidad; se exponen executionMode y traceBindings.
- La demo añade ingesta, reintento, formato normalizado, filtros, consulta y replay con
  un perfil HTTP ausente. Usa evidencia sintética con un éxito y un fallo deliberado.
- Verificación: 1.310 tests unitarios/integración pasan, con cobertura global 98,25% y
  cobertura local de líneas ejecutables nuevas 96,39% (Sonar calcula su propia métrica).
  Ruff y generación reproducible pasan. Demo completa 4–9 finalizada con éxito contra
  PostgreSQL, LiteLLM y Ollama: gate y CLI PASS, GEPA completado, experimento de candidatos
  y replay offline verificados. No se presupone que el candidato mejore el prompt base.
- Revisión: contrato → release avh-evalscore-api-v0.9.0 → sincronización selector/hash
  del backend → validación final y merge del backend. Después, publicar v0.6.0 del backend
  (versión ya declarada; última release publicada v0.4.0), si no se publica otra antes.
  No se ha mergeado ni publicado ninguna release. Detalles en [trace-import.md](trace-import.md).


Revisión y guía ampliada (2026-12-31, issue #88): se estabiliza la espera del
leaderboard en navegador y se refuerzan las comprobaciones numéricas de las demos.
El runner conjunto separa los flujos para respetar el límite de peticiones del usuario
local. La guía incorpora capturas reales, arranque Docker/nativo, referencia de las
60 operaciones del contrato 0.9.0 y sus 164 modelos, ejemplos validados y un recorrido
API determinista ejecutado contra PostgreSQL. Revisión previa: 54 unitarios frontend,
58 E2E, 1.100 unitarios backend, 211 integración y cinco demos reales aprobadas.
Estos resultados no certifican proveedores externos ni un despliegue OIDC real.

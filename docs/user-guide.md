# Guía de uso de Evalscore

Evalscore permite definir qué debe hacer un sistema basado en LLM, ejecutarlo,
examinar sus evidencias y comparar cambios. Esta guía describe el frontend W1–W6
y el backend del contrato **0.9.0**. Los nombres de botones se mantienen en inglés
para que coincidan con la aplicación.

## Índice

- [Instalación y arranque: Docker, desarrollo y configuración](getting-started.md)
- [Conceptos y navegación](#conceptos-y-navegación)
- [Evaluaciones, scorecards y casos](#evaluaciones-scorecards-y-casos)
- [Ejecuciones y evidencias](#ejecuciones-y-evidencias)
- [Experimentos y comparaciones](#experimentos-y-comparaciones)
- [Prompts y optimización](#prompts-y-optimización)
- [Anotaciones y calibración](#anotaciones-y-calibración)
- [Trazas importadas](#trazas-importadas)
- [Recorrido ejecutable del backend](backend-walkthrough.md)
- [Referencia de los 60 endpoints](api/index.md), [convenciones](api/README.md) y [modelos](api/schemas.md)
- [Verificación y resolución de problemas](#verificación-y-resolución-de-problemas)

Las capturas son de la aplicación real con datos sintéticos de las demos locales.
Sus UUID, fechas, resultados y nombres no tienen que coincidir con tu instalación.
No representan mediciones de calidad generalizables a otros modelos o datasets.

## Conceptos y navegación

| Concepto | Qué representa | Qué se conserva |
| --- | --- | --- |
| Evaluation / suite | Target, scorecard, repeticiones y concurrencia | La definición se puede editar |
| Case | Entrada y referencias de un escenario | Los runs toman sus propias instantáneas al programarse |
| Target | Sistema que genera la respuesta | El perfil identifica configuración del servidor, no contiene claves en la UI |
| Judge | Modelo que puntúa cuando la métrica lo necesita | Sus llamadas y costes son independientes del target |
| Scorecard | Métricas con ID, umbral, peso y parámetros | Se fija en el snapshot de cada run |
| Run | Ejecución de una suite o de un caso | Configuración, resultados, trazas y prompt resuelto |
| Result / attempt | Un intento de un caso | Métricas individuales, veredicto, errores y uso |
| Experiment | Varios targets evaluados sobre los mismos casos | Un run por variante y un baseline del experimento |
| Baseline | Run de referencia de una evaluación | Se puede cambiar o quitar sin borrar el run |
| Gate policy | Reglas de aceptación/regresión | Su configuración se gestiona mediante API |
| Prompt version | Contenido inmutable de un prompt LOCAL | Crear otra versión nunca reescribe la anterior |
| Imported trace | Evidencia externa persistida | UUID de snapshot distinto del identificador externo |

Abre `http://localhost:5173`. La barra lateral permite acceder a **Overview**,
**Evaluations**, **Metric catalog**, **Experiments**, **Prompts**, **Optimizations**
y **Imported traces**. En móvil se abre con el botón de menú. El botón de tema
alterna claro/oscuro y conserva la selección. Los enlaces directos se pueden
recargar; los listados muestran paginación y estados vacíos, no datos de ejemplo
embebidos. En modo OIDC hay que iniciar sesión; **Sign out locally** elimina la
sesión de la aplicación, no la sesión SSO del proveedor.

## Evaluaciones, scorecards y casos

### Crear la definición

1. En **Evaluations**, crea una evaluación y escribe un nombre identificable.
2. Elige **Target kind**, **Target profile** y, si corresponde, **Target model**.
   La demo usa `LITELLM`, `local-gateway` y `local-model`. `HTTP` no pide modelo;
   `AILLM_RUNTIME` utiliza un perfil del servidor. Descubrir un modelo no lo ejecuta.
3. Configura **Repetitions** (1–100 intentos por caso) y **Concurrency** (1–20).
   Una suite de 10 casos con 3 repeticiones programa 30 intentos.
4. Añade al menos una métrica con **Add metric**. El **Identifier** es su clave
   dentro del scorecard: debe ser único. **Threshold** es el mínimo aprobado;
   **Weight** afecta a la media, no sustituye los veredictos de las métricas.
5. Revisa los requisitos en **Metric catalog**. `EXACT_MATCH` y `PATTERN_MATCH`
   no requieren juez; otras métricas pueden necesitarlo y exigir referencias,
   contexto, herramientas u otros campos. Configura perfil/modelo de juez si procede.
6. Guarda con **Save evaluation**. Los errores de validación se muestran conservando
   el formulario. Editar la definición no cambia los snapshots de runs anteriores.

Ejemplo sencillo: métrica `exact`, tipo `EXACT_MATCH`, umbral `1`, peso `1`,
parámetros `{}`. El proveedor compara texto tras quitar espacios al principio/final;
`READY` y `WRONG` dan scores 1 y 0 respectivamente. Un umbral 0.8 no significa
“permitir 80 % de toxicidad”: todas las métricas expuestas siguen la dirección
mayor score = mejor resultado.

En **Advanced target options** puedes indicar parámetros, referencias de prompt o
herramientas simuladas. El editor espera un objeto JSON; no pegues claves de proveedor.
Para utilizar un prompt creado en **Prompts**:

```json
{
  "parameters": {"temperature": 0, "maxTokens": 128},
  "promptRef": {
    "source": "LOCAL",
    "promptId": "UUID_DEL_PROMPT",
    "version": 1
  }
}
```

Sustituye el UUID por uno real. Los campos exactos de cada target están en
[TargetConfiguration](api/schemas.md#targetconfiguration). Los perfiles y secretos
se configuran en el backend, no se crean desde el navegador.

### Añadir y editar casos

En el detalle de la evaluación, **Add case** abre el editor:

| Kind | Entrada | Ejemplo de uso |
| --- | --- | --- |
| `SINGLE_TURN` | `input` y referencia `expectedOutput` cuando se requiere | Pregunta/respuesta, comparación exacta, RAG |
| `MULTI_TURN` | Array de mensajes `role`/`content` | Contexto de conversación y métricas conversacionales |
| `TRAJECTORY` | `input` y expectativas de pasos | Verificar herramientas, orden y pasos prohibidos |

Para un caso simple escribe `Reply exactly READY.` y referencia `READY`.
En mensajes conversacionales, usa JSON como:

```json
[
  {"role": "user", "content": "Mi nombre es Ana."},
  {"role": "assistant", "content": "Hola, Ana."},
  {"role": "user", "content": "¿Cómo me llamo?"}
]
```

Selecciona métricas compatibles con el tipo de caso: cambiar el editor a
conversación no convierte una métrica de otro tipo en compatible.
Para una trayectoria, el editor de expectativas puede contener:

```json
{"expectedSteps": [{"kind": "TOOL", "name": "search"}], "strictOrder": true}
```

La expectativa no crea la herramienta: el target debe poder ejecutarla. El orden
estricto comprueba una subsecuencia de pasos distintos; una trayectoria puede
fallar aunque el score de texto sea alto. Los campos adicionales aceptan `context`,
`retrievalContext`, `variables`, `expectedTools` y `tags`; consulta
[los modelos de caso](api/schemas.md#createevaluationcaserequest).
**Edit case** modifica la definición y **Run case** ejecuta solo ese caso.

### Importar y exportar datasets

**Export JSONL** descarga objetos de creación de caso sin UUID ni fechas. **Import
JSONL** añade casos; no reemplaza los existentes ni evita duplicados. Cada línea
no vacía es un objeto JSON independiente, no un array:

```json
{"kind":"SINGLE_TURN","input":"Reply READY.","expectedOutput":"READY","tags":["smoke"]}
{"kind":"SINGLE_TURN","input":"Reply HELLO.","expectedOutput":"HELLO"}
```

Límite: 1.000 casos y 5 MiB por importación. La importación es atómica: si falla
una línea, no se añade parcialmente el resto. El frontend valida antes de enviar;
el backend vuelve a validar. Conserva el fichero original para corregirlo.

## Ejecuciones y evidencias

**Run evaluation** programa la suite y abre el run. Su ciclo habitual es
`CREATED → RUNNING → COMPLETED`; `FAILED` indica un fallo a nivel de ejecución
(por ejemplo, configuración no disponible), y `CANCELLED` una cancelación.
**Cancel run** pide confirmación y solo se ofrece mientras está activo; los intentos
ya guardados permanecen disponibles. Cancelar un run terminal por API da conflicto.

![Resumen de un run real de demo](images/run.png)

Un run `COMPLETED` puede contener intentos `ERROR`; no significa que todo haya
aprobado. La UI muestra aprobados, fallidos y errores por separado. La tasa de éxito
incluye los errores en el denominador. Con un aprobado y un error, es **50 %**.

- `PASSED`: todas las métricas alcanzan su umbral y la trayectoria, si existe, pasa.
- `FAILED` en un resultado: fallo de calidad o trayectoria, con score disponible.
- `ERROR`: fallo técnico/requisitos; score y veredicto pueden ser `null`, no cero.
- El score agregado es una media ponderada informativa. Una métrica reprobada no
  queda compensada automáticamente por otra de mayor peso.
- Los costes desconocidos se muestran como **Unknown**, no como 0 USD. Las cifras
  reportadas por proveedores no sustituyen una factura.

Filtra por estado y recorre las páginas de resultados. **Inspect result** abre:
referencia esperada, salida real, scores, razonamiento, errores, trayectoria,
eficiencia y trazas del target/juez. El listado puede mostrar previews de 5.000
caracteres; al inspeccionar se solicita la evidencia completa persistida. Si el
límite de almacenamiento truncó la evidencia, la UI lo indica y no puede recuperar
el contenido descartado.

![Inspección de salida y trazas](images/run-evidence.png)

La referencia esperada del drawer corresponde al **caso actual** y está etiquetada
así: puede haber cambiado desde el run. Consulta **Immutable evaluation and prompt
snapshot** para la configuración fijada en el run. Una traza contiene tiempos,
pasos y, cuando existen, llamadas a herramientas y auditorías de decisiones.

En un run completado, **Reliability sample k** muestra `pass@k` (al menos un éxito
entre k intentos) y `pass^k` (todos los k intentos exitosos). Se calculan con los
intentos ya almacenados, no crean llamadas nuevas. `k` no puede superar el tamaño
de muestra de ningún caso. Los errores cuentan como intentos sin éxito.

En la pestaña **Runs** de la evaluación se ve el historial. El gráfico representa
solo runs completados de la página visible. **Set as baseline** selecciona un run
completado; **Clear baseline** elimina esa referencia sin borrar evidencias.

## Experimentos y comparaciones

### Variantes y leaderboard

1. En **Experiments**, abre el asistente de creación y busca una evaluación.
2. Define 2–10 variantes con nombres únicos. Cambia modelo, parámetros o referencia
   de prompt en las opciones del target; selecciona la variante baseline.
3. Elige 1–10 repeticiones. La opción de arena necesita juez y criterios: compara
   las respuestas entre variantes y añade llamadas al juez.
4. **Review experiment** presenta el número de intentos; no es una cotización.
5. **Create and run experiment** crea los runs y abre el seguimiento.

![Leaderboard y análisis de un experimento](images/experiment.png)

La tabla muestra score e intervalo de confianza, pass rate, fiabilidad, coste,
latencia, Elo, victorias/derrotas/empates y pertenencia a Pareto. **Rating source**
indica si el Elo procede de scores o arena. Un candidato sin estadísticas comparables
se identifica como tal; no se presenta como baseline. Una arena fallida conserva su
error aunque los runs de las variantes hayan terminado correctamente.

El gráfico de calidad/coste/latencia omite variantes sin alguna dimensión conocida.
**Load case heatmap** descarga todas las páginas de intentos por variante y permite
localizar casos problemáticos. Los errores se cuentan aparte de la media de scores.
La matriz de herramientas distingue herramientas esperadas, usadas, ausentes y extra;
la vista está limitada a 30 filas/columnas y el listado conserva los conteos no nulos.

### Regresiones y policy gates

Desde un run completado, pulsa **Compare run**, elige un baseline completado de la
misma evaluación o el configurado y pulsa **Compare**. La comparación muestra
`candidato − baseline`: un delta negativo de score indica empeoramiento. Inspecciona
resumen, métricas, casos, intervalo de diferencia y significación; sin datos pareados
suficientes no se puede afirmar una mejora.

![Comparación y reglas del gate](images/comparison.png)

Una política puede exigir tasa mínima de aprobados, limitar caída de score o aumento
de coste y exigir métricas. `errorPolicy=FAIL` cuenta errores como fallos; `EXCLUDE`
los ignora. El frontend presenta el veredicto y cada check devueltos por el backend;
la ausencia de política no equivale a aprobación. **La edición de la política es
por API**, mediante los [endpoints de comparaciones](api/comparisons.md). Para CI,
consulta [el ejemplo de acción](examples/evalscore-gate.yml) y el CLI en
[la documentación técnica](../code/README.md).

## Prompts y optimización

### Registro y versiones

En **Prompts** crea un prompt LOCAL con nombre único, descripción y mensajes de
sistema/usuario/asistente. Las variables usan `{{nombre}}`: letras o `_` al inicio,
después letras, números o `_`. Los valores se suministran en `variables` de los casos.
Hay un máximo de 50 mensajes, 50.000 caracteres por contenido y 100 variables.

![Registro LOCAL y versiones](images/prompts.png)

La primera creación genera v1. El detalle muestra contenido, origen y hash. Selecciona
una versión del historial paginado para comparar sus roles y texto con su predecesora.
Crear una versión inicializa el editor con la seleccionada; guarda una versión nueva,
no cambia las anteriores. Si falla el guardado, conserva el borrador y revisa el error.
Los cambios de nombre/descripción del prompt también están disponibles por API.

El registro **LiteLLM prompts · read only** permite seleccionar un perfil y consultar
prompts remotos. `UNAVAILABLE` significa que el proveedor no está disponible, no que
el registro esté vacío. `template=null` significa que no expone la plantilla. **LOCAL**
se refiere al registro de Evalscore, no a que el modelo se ejecute en tu ordenador.

### Optimizar y evaluar candidatos

1. Ejecuta una suite con prompt LOCAL y juez configurado. El run fuente debe estar
   `COMPLETED` y tener al menos dos casos distintos con métricas seleccionadas fallidas.
2. En **Optimizations**, pega el **Completed source run ID**. Selecciona métricas;
   ninguna selección utiliza todas las métricas del run fuente.
3. Configura **Iterations** (1–10), **Maximum candidates** (1–5) y semilla.
4. **Start optimizer** programa GEPA. Puede tardar minutos en CPU. Revisa el historial
   de trabajos, sus estados y errores; no cierres un fallo atribuyéndolo a mala calidad.
5. Selecciona un candidato para inspeccionar el diff contra el prompt base.
6. Da nombre al experimento y pulsa **Create experiment**: evalúa el baseline y
   **todos** los candidatos, no solo el seleccionado para inspección.
7. **Open experiment** lleva al leaderboard para revisar calidad, costes y regresiones.

![Optimización terminada y experimento de candidatos](images/optimization.png)

Un candidato **unchanged** es una salida válida y no implica mejora. La optimización
no promociona automáticamente ningún prompt. Usa un dataset reservado para comprobar
si la mejora se mantiene fuera de los casos de entrenamiento.

## Anotaciones y calibración

Desde un run `COMPLETED`, abre **Inspect result → Annotate [metricId]**. Introduce
etiqueta humana pass/fail, score entre 0 y 1, o ambos; al menos uno es obligatorio.
La etiqueta no se infiere del score: `false` y `0` son valores válidos, no ausencias.
El comentario es opcional, con máximo 4.000 caracteres.

![Anotación humana de una métrica](images/annotation.png)

**Save annotation** reemplaza la anotación completa, incluidos campos vaciados.
Recargar permite comprobar que se guardó. **Delete annotation** pide confirmación.
Ninguna de estas operaciones modifica el resultado original del juez. Se puede
anotar una métrica con error, pero queda excluida de calibración si no tiene score.

**Run calibration** analiza ese run. **Evaluation calibration** agrega runs
completados anotados cuyo scorecard coincide exactamente con el actual y enumera los
excluidos. Cambiar umbrales puede dejar evidencia histórica fuera de la agregación.

![Calibración y procedencia de la evidencia](images/calibration.png)

| Medida | Lectura |
| --- | --- |
| Agreement | Fracción de etiquetas humanas y veredictos del juez coincidentes |
| Cohen κ | Acuerdo corregido por el esperado por azar |
| Spearman ρ | Asociación por rangos entre scores humanos y del juez |
| Confusion | Filas = referencia humana; columnas = predicción del juez |
| Suggested threshold | Sugerencia informativa, sin cambiar el scorecard |
| `—` | Dato no disponible, muestra insuficiente o sin variación; no significa 0 |

Una anotación solo con score contribuye a correlación, no a acuerdo de etiquetas.
Los counts de anotaciones, pares y excluidos explican el denominador. Las anotaciones
de las demos son sintéticas y no prueban validez humana independiente.

<details>
<summary>Vista móvil de calibración</summary>

![Calibración en móvil](images/mobile-calibration.png)

</details>

## Trazas importadas

**Imported traces** permite filtrar por ID externo de traza y sesión, paginar y abrir
el snapshot. **Import trace JSON** acepta un objeto normalizado o un array de eventos
LiteLLM StandardLoggingPayload de chat completions. No acepta una URL a una traza.
Límites: 5 MiB y hasta 100 eventos por batch; el batch se valida atómicamente.

![Detalle de una traza externa](images/trace-detail.png)

Reintentar evidencia normalizada idéntica reutiliza el snapshot; contenido diferente
crea otro. Los eventos se agrupan dentro de cada petición y no se van añadiendo a un
snapshot anterior. Se conserva la salida final, incluso si está vacía: no se sustituye
por una respuesta intermedia. El ID externo es una etiqueta; los enlaces y bindings
usan el UUID persistido del snapshot.

1. Selecciona hasta 100 snapshots; la selección se mantiene al cambiar página/filtro.
2. Busca una evaluación y asigna cada snapshot a un caso existente distinto.
3. Revisa que entrada, referencia y evidencia correspondan realmente al mismo escenario.
4. **Review trace run** muestra bindings y scorecard.
5. **Evaluate selected traces** programa el run y abre sus resultados.

![Revisión de los bindings antes de ejecutar](images/trace-review.png)

El modo **IMPORTED** no llama al target, no resuelve su prompt y usa un intento por
caso sin modificar las repeticiones de la suite. Las métricas con juez sí pueden
llamar al juez. Evidencia con ejecución fallida o sin texto final genera `ERROR`.
**Imported evidence bindings** enlaza cada caso con su snapshot. El run admite las
comparaciones, fiabilidad y anotaciones habituales. Para callbacks y clave de ingesta,
consulta [trace-import.md](trace-import.md).

## Verificación y resolución de problemas

Las cinco demos reales crean datos sintéticos persistentes y guardan capturas en
`/tmp`. Ejecuta desde `web/`, con la pila demo y web arrancada:

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:all
```

El runner para ante un fallo y deja 61 segundos entre flujos: todos comparten el
usuario local y su límite de 120 peticiones/minuto. No ejecutes simultáneamente otra
batería de demos con ese usuario. Los comandos individuales están en
[web/README.md](../web/README.md#validation). La demo de trazas no llama modelos;
las otras utilizan el modelo local y la optimización también utiliza el juez.

| Síntoma | Qué comprobar |
| --- | --- |
| Pantalla de configuración inválida | `/config.json`, URL de API y modo de autenticación |
| 401 | Token, issuer/audience/JWKS o modo local; inicia sesión de nuevo |
| 404 | ID, usuario propietario, recurso o baseline/anotación aún no configurados |
| 409 | Operación incompatible con el estado, o nombre de prompt ya existente |
| 422 | Campos y límites del contrato; requisitos de casos y métricas |
| 429 | Espera la ventana indicada por `Retry-After`; evita repetir clics |
| 502 | Disponibilidad del proveedor; también puede aparecer mientras reinicia la API detrás de Nginx |
| Run `COMPLETED` con errores | Inspecciona cada intento, código de error y evidencia |
| Sin gráficos de coste | El proveedor no reportó alguna dimensión; no implica coste cero |
| Optimización sin mejora | Inspecciona candidatos y dataset reservado; no hay garantía de mejora |
| Demo falla al arrancar | Espera a `--wait`/health checks antes de abrir o probar la UI |

Consulta [arranque y diagnóstico](getting-started.md) para comandos de logs, puertos,
base de tests y comprobaciones. La validación local cubre las demos descritas y tests
con fixtures; no sustituye comprobar OIDC y proveedores concretos de tu despliegue.

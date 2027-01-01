# Uso de la API de Evalscore

[Guía de la aplicación](../user-guide.md) · [Arranque](../getting-started.md) ·
[60 endpoints](index.md) · [Diccionario de modelos](schemas.md) ·
[Recorrido ejecutable](../backend-walkthrough.md)

## Preparación

Con la API local arrancada:

```bash
export API_URL=http://localhost:8080
export TOKEN=local-development
curl --fail-with-body -sS "$API_URL/v1/catalog/metrics" \
  -H "Authorization: Bearer $TOKEN"
```

El token anterior solo funciona con el mock local. En un despliegue OIDC, usa un
access token aceptado por issuer/audience/JWKS del backend. Los recursos están
asociados al sujeto autenticado; no reutilices UUID de otro usuario esperando
acceso. `/health/live` y `/health/ready` no requieren autenticación.
`POST /v1/traces` admite además la clave de ingesta configurada, exclusivamente
para escritura de trazas. [Configuración de ingesta](../trace-import.md).

El contrato fijado es [OpenAPI 0.9.0](../../web/contracts/openapi.yml). La versión
del contrato no es la del paquete backend. Las fichas se organizan por funcionalidad:

| Grupo | Qué permite |
| --- | --- |
| [Evaluaciones](evaluations.md) | Crear/editar definición, casos e importar/exportar JSONL |
| [Runs](runs.md) | Programar suite/caso, cancelar, leer resultados y trazas |
| [Comparaciones](comparisons.md) | Configurar baseline/política, comparar y obtener gate |
| [Experimentos](experiments.md) | Ejecutar variantes y consultar leaderboard |
| [Prompts](prompts.md) | Registro LOCAL y versiones inmutables |
| [Catálogo](catalog.md) | Descubrir métricas, perfiles, modelos y prompts remotos |
| [Fiabilidad](reliability.md) | pass@k/pass^k, anotaciones y calibración |
| [Optimización](optimizations.md) | Programar GEPA y comparar candidatos |
| [Trazas](traces.md) | Importar evidencia y evaluarla sin ejecutar target |
| [Salud](health.md) | Liveness y readiness |

## Cómo leer las fichas y ejemplos

Cada operación incluye método/ruta, propósito, parámetros, cuerpo, respuesta,
errores, `curl` y respuesta JSON. Los enlaces de tipos llevan a la definición completa
de los campos anidados, incluidos variantes `oneOf`, enums, obligatoriedad y límites.
Las descripciones técnicas se reproducen del contrato en inglés para no perder sus
condiciones; la guía de uso y estas convenciones explican su aplicación en español.

Los ejemplos son **ilustrativos e independientes**, derivados de datos sintéticos
locales y adaptados para mostrar estados de creación y edición. No implican que
esos IDs existan en tu base ni que puedas ejecutar las 60 fichas en cualquier orden.
Reemplaza los UUID por los devueltos en tus peticiones. El detalle de prompt remoto
requiere que exista ese recurso en tu gateway; es un ejemplo de formato, no un
recurso preinstalado. Los catálogos de ejemplo pueden contener un solo elemento;
la cantidad real depende del despliegue. Los mensajes de los modelos no tienen un
resultado fijo garantizado.

Para un ejemplo que sí se puede ejecutar de principio a fin sin copiar IDs, usa
[el recorrido completo](../backend-walkthrough.md): crea sus propios recursos,
conserva sus identificadores y verifica las respuestas. Para los flujos con modelos,
utiliza las demos `test:live:*` de la [guía del frontend](../user-guide.md).

## Campos y semántica comunes

| Campo | Significado |
| --- | --- |
| `id` | Identificador del recurso; UUID salvo identificadores explícitos de catálogos/proveedores |
| `evaluationId` | Suite a la que pertenece el recurso |
| `caseId` | Caso de la suite; un binding de traza debe referenciar un caso existente de esa suite |
| `runId` | Ejecución concreta; un resultado también tiene su propio `id` |
| `metricId` | ID que elegiste en el scorecard, no el tipo/kind de la métrica |
| `profile` | Nombre de configuración del servidor, nunca una clave de API |
| `kind` / `source` | Discriminador del tipo concreto de caso, target o referencia de prompt |
| `createdAt` / `updatedAt` | Instantes RFC 3339; generados por el servidor |
| `score` | Valor normalizado entre 0 y 1, o null si no se puede evaluar |
| `passed` | Veredicto booleano; null cuando no existe veredicto; no confundir false con ausente |
| `summary` | Conteo de intentos procesados, no el resultado de un único caso |
| `results` | Intentos persistidos; lista detallada o endpoint paginado según la operación |
| `snapshot` | Configuración fijada al programar el run |
| `promptSnapshot` | Prompt resuelto y fijado para el run |
| `traceBindings[].traceId` | UUID de snapshot importado; no el `traceId` externo de su contenido |
| `costUsd` | Coste reportado; null = desconocido, no gratuito |
| `data` / `pagination` | Elementos de página y metadatos; `total` cuenta los registros filtrados |

`required` exige presencia del campo. `nullable` permite null; es distinto de omitir
un campo opcional. Los objetos que declaran `additionalProperties: false` rechazan
campos desconocidos. JSON no admite NaN/Infinity. Los límites de tamaño también se
aplican en el servidor aunque el cliente haya validado antes.

### Listados

Los listados paginados usan `offset` (desde 0) y `limit` (por defecto 20, máximo 100).
Los filtros, `sortBy` y `order` disponibles se enumeran en **cada endpoint**; no todos
soportan los mismos. `pagination.total` es el total después de filtrar, no el tamaño
de la página. Incrementa offset hasta alcanzar total. El nombre de evaluación se
filtra sin tratar `%` o `_` del usuario como comodines SQL. Una colección vacía es
un 200 con `data: []`, no un 404. La ausencia del recurso padre sí puede dar 404.

### Escrituras y procesos asíncronos

- Un 201 crea un recurso. Usa `Location` si la operación la declara y el `id` devuelto.
- Un 202 acepta trabajo: no garantiza que haya aprobado ni terminado. Consulta el
  recurso hasta estado terminal; evita polling excesivo.
- Runs: `CREATED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`. Un run completado
  puede tener intentos ERROR. Experimentos: `RUNNING`, `COMPLETED`, `FAILED`.
  Optimización: `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`.
- PATCH de evaluación/prompt modifica los campos enviados; las configuraciones
  anidadas se suministran completas cuando se cambian. PATCH de caso recibe la
  definición completa del caso según su kind.
- PUT de anotación reemplaza todos sus campos, no añade una revisión al histórico.
  PUT de gate reemplaza la política; explicita los límites que quieras conservar.
- Los POST de creación pueden crear duplicados al reintentarse; no asumas idempotencia.
  La importación de trazas sí deduplica evidencia normalizada idéntica. JSONL añade casos.
- DELETE existe para baseline, gate policy y anotaciones. **No hay DELETE de suites,
  casos, runs, experimentos, prompts, optimizaciones ni snapshots de trazas en 0.9.0**.
  Cancelar un run no lo borra.

### Resultados, comparaciones y calibración

El score agregado pondera las métricas; para aprobar deben aprobar todas y la
trayectoria cuando corresponda. En comparación, los deltas son candidato menos
baseline. Las políticas y comparaciones se calculan sobre evidencias almacenadas,
no repiten llamadas al target. El gate tiene sus propios veredictos/checks; si no
hay política no interpretes la ausencia como PASS. Lee el enum de la respuesta,
no lo deduzcas de un único score.

`pass@k` estima al menos un éxito; `pass^k`, todos los k éxitos. ERROR cuenta como
intento fallido para fiabilidad. Las etiquetas humanas son la referencia de la
matriz de confusión y los veredictos del juez son la predicción. Anotaciones solo
con score no aportan pares de etiquetas. Los umbrales sugeridos no se aplican solos.

## Errores

La mayoría de errores usa `application/problem+json`. Las fichas enumeran los
códigos declarados por operación; los middleware también pueden devolver 429 y
límites de cuerpo. Un proxy puede generar su propio 502 sin un Problem JSON.

```json
{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "detail": "Too many requests. Try again later."
}
```

| HTTP | Acción del cliente |
| --- | --- |
| 400 | Corregir JSON o formato de petición; la importación puede señalar líneas inválidas |
| 401 | Obtener/configurar un Bearer válido |
| 404 | Comprobar ID, propiedad y existencia; baseline/política/anotación pueden no estar configurados |
| 409 | Revisar estado (por ejemplo cancelación terminal) o conflicto de nombre |
| 413 | Reducir/dividir importación; máximo 5 MiB donde se aplica |
| 415 | Usar el Content-Type de la operación, especialmente JSONL |
| 422 | Revisar campos, relaciones, requisitos, métricas o elegibilidad del run |
| 429 | Respetar `Retry-After: 60`; límite de 120 peticiones/minuto por sujeto en el proceso |
| 500 | Error interno; conservar contexto/IDs y revisar logs del servidor |
| 502 | Proveedor no disponible o fallo del proxy; revisar disponibilidad |
| 503 | Readiness no preparada; esperar o diagnosticar dependencias |

No se devuelven secretos ni detalles internos de proveedor en los Problem. Un
mensaje dentro de un resultado ERROR debe inspeccionarse aunque la petición HTTP
que recuperó el run haya devuelto 200.

## Mantener esta referencia

[examples.json](examples.json) contiene ejemplos de las 60 operaciones. El generador
valida requests, responses y parámetros de ruta frente al contrato, y renderiza los
campos y límites directamente. No consulta la red ni modifica datos de la API.

```bash
# Desde la raíz, después de instalar dependencias dev del backend
code/.venv/bin/python docs/scripts/build_api_reference.py
code/.venv/bin/python docs/scripts/build_api_reference.py --check
```

Al cambiar el contrato, actualiza ejemplos y vuelve a generar; `--check` falla si
falta una operación o los documentos renderizados están desactualizados. Validar
el esquema no demuestra elegibilidad de negocio o existencia de IDs: para eso
están el recorrido real, las demos y los tests de integración.

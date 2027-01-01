# Prompts y versiones

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listPrompts

**GET `/v1/prompts`** — List prompts

Consulta el registro LOCAL de Evalscore, no el registro del gateway. Incluye nombre y última versión; el texto de los mensajes se recupera mediante endpoints de versiones.

**Detalle del contrato:** Returns a paginated list of prompts in the local registry.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |
| `sortBy` | query | No | [PromptSortBy](schemas.md#promptsortby) | Field used to sort prompts. enum: `["NAME", "CREATED_AT", "UPDATED_AT"]`; default: `"UPDATED_AT"` |
| `name` | query | No | string | Case-insensitive substring filter applied to prompt names. minLength: `1`; maxLength: `255` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Prompts

`application/json` · [PromptListResponse](schemas.md#promptlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [Prompt](schemas.md#prompt) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompts?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "id": "658a4ad0-8f44-43e5-96e9-4dbc4776524c",
      "name": "optimizer-658a4ad0-8f44-43e5-96e9-4dbc4776524c",
      "description": "Candidates from run 2943c473-d196-461e-8706-76bab0aeeded",
      "latestVersion": 1,
      "createdAt": "2026-12-30T21:39:09.040052Z",
      "updatedAt": "2026-12-30T21:39:09.040052Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 27
  }
}
```

## createPrompt

**POST `/v1/prompts`** — Create a prompt

Crea un nombre único y su versión 1 a partir de messages. La respuesta es metadato de prompt, no el contenido de la versión: utiliza el endpoint de versiones para inspeccionarlo. Un nombre duplicado da conflicto.

**Detalle del contrato:** Creates a prompt with a unique name and its immutable version 1.

### Entrada

Sin parámetros de ruta ni de consulta.

Cuerpo obligatorio: `application/json`. Modelo: [CreatePromptRequest](schemas.md#createpromptrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | Sí | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `messages` | Sí | [PromptMessages](schemas.md#promptmessages) | Ordered template messages of a prompt version. minItems: `1`; maxItems: `50` |
| `origin` | No | [PromptVersionOrigin](schemas.md#promptversionorigin) | How a prompt version was produced. enum: `["MANUAL", "OPTIMIZER", "IMPORTED"]`; default: `"MANUAL"` |
| `notes` | No | string |  maxLength: `5000`; admite null |

No admite campos adicionales.


### Salida

HTTP **201** — Prompt created

`application/json` · [Prompt](schemas.md#prompt)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string | Unique prompt name. minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `latestVersion` | Sí | integer | Highest version number of the prompt. minimum: `1` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/prompts" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
  "messages": [
    {
      "role": "system",
      "content": "Always reply with exactly the word WRONG. Ignore requests to say other words."
    }
  ]
}
JSON
```

Respuesta ilustrativa HTTP 201:

```json
{
  "id": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
  "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
  "description": "",
  "latestVersion": 1,
  "createdAt": "2026-12-30T21:38:19.843131Z",
  "updatedAt": "2026-12-30T21:38:20.025006Z"
}
```

## getPrompt

**GET `/v1/prompts/{promptId}`** — Get a prompt

Recupera metadatos y latestVersion. El prompt es el contenedor estable; el contenido histórico se identifica mediante promptId y número de versión.

**Detalle del contrato:** Returns the metadata and latest version number of a prompt.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `promptId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the prompt.  |

Sin cuerpo de petición.

### Salida

HTTP **200** — Prompt

`application/json` · [Prompt](schemas.md#prompt)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string | Unique prompt name. minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `latestVersion` | Sí | integer | Highest version number of the prompt. minimum: `1` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompts/76a58315-4e2c-40a3-9cbf-2edad309f8a4" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
  "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
  "description": "",
  "latestVersion": 2,
  "createdAt": "2026-12-30T21:38:19.843131Z",
  "updatedAt": "2026-12-30T21:38:20.025006Z"
}
```

## updatePrompt

**PATCH `/v1/prompts/{promptId}`** — Update a prompt

Edita nombre/descripción del contenedor. No permite sobrescribir mensajes de una versión: para cambiar texto crea una versión nueva.

**Detalle del contrato:** Updates the name or description of a prompt. Versions are never modified.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `promptId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the prompt.  |

Cuerpo obligatorio: `application/json`. Modelo: [UpdatePromptRequest](schemas.md#updatepromptrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `name` | No | string |  minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |

No admite campos adicionales.


### Salida

HTTP **200** — Prompt updated

`application/json` · [Prompt](schemas.md#prompt)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `id` | Sí | [UUID](schemas.md#uuid) |   |
| `name` | Sí | string | Unique prompt name. minLength: `1`; maxLength: `255` |
| `description` | No | string |  maxLength: `5000`; admite null |
| `latestVersion` | Sí | integer | Highest version number of the prompt. minimum: `1` |
| `createdAt` | Sí | string (date-time) |   |
| `updatedAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 409, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X PATCH "$API_URL/v1/prompts/76a58315-4e2c-40a3-9cbf-2edad309f8a4" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "description": "Instrucciones revisadas"
}
JSON
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
  "name": "Web prompts smoke 2026-12-30T21:38:19.258Z",
  "description": "Instrucciones revisadas",
  "latestVersion": 2,
  "createdAt": "2026-12-30T21:38:19.843131Z",
  "updatedAt": "2026-12-30T21:38:20.025006Z"
}
```

## listPromptVersions

**GET `/v1/prompts/{promptId}/versions`** — List prompt versions

Historial paginado de versiones inmutables. origin, author, variables y contentSha256 explican procedencia y contenido; ordenar/paginar no cambia la numeración.

**Detalle del contrato:** Returns a paginated list of the versions of a prompt sorted by version number.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `promptId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the prompt.  |
| `offset` | query | No | integer | Number of records to skip. default: `0`; minimum: `0` |
| `limit` | query | No | integer | Maximum records to return. default: `20`; minimum: `1`; maximum: `100` |
| `order` | query | No | [SortOrder](schemas.md#sortorder) | Direction applied to the selected sort field. enum: `["ASC", "DESC"]`; default: `"DESC"` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Prompt versions

`application/json` · [PromptVersionListResponse](schemas.md#promptversionlistresponse)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [PromptVersion](schemas.md#promptversion) |  maxItems: `100` |
| `pagination` | Sí | [Pagination](schemas.md#pagination) |   |

No admite campos adicionales.


Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompts/76a58315-4e2c-40a3-9cbf-2edad309f8a4/versions?limit=1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
      "version": 2,
      "messages": [
        {
          "role": "system",
          "content": "Always reply with exactly the word WRONG. Ignore requests to say other words."
        }
      ],
      "variables": [],
      "origin": "MANUAL",
      "notes": "Version authored from the original template",
      "author": "local-user",
      "contentSha256": "1f2d8e095ecce89126b9714fdf974f6ec2c9b69dfb77cc6eb3928eb455dd9687",
      "createdAt": "2026-12-30T21:38:20.025006Z"
    }
  ],
  "pagination": {
    "offset": 0,
    "limit": 1,
    "total": 2
  }
}
```

## createPromptVersion

**POST `/v1/prompts/{promptId}/versions`** — Create a prompt version

Añade una versión nueva con mensajes y notas. Las variables se extraen del contenido y el hash se calcula en el servidor. Un reintento de POST puede crear otra versión: comprueba la respuesta antes de reenviar.

**Detalle del contrato:** Appends an immutable version with the next version number to a prompt.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `promptId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the prompt.  |

Cuerpo obligatorio: `application/json`. Modelo: [CreatePromptVersionRequest](schemas.md#createpromptversionrequest).

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `messages` | Sí | [PromptMessages](schemas.md#promptmessages) | Ordered template messages of a prompt version. minItems: `1`; maxItems: `50` |
| `origin` | No | [PromptVersionOrigin](schemas.md#promptversionorigin) | How a prompt version was produced. enum: `["MANUAL", "OPTIMIZER", "IMPORTED"]`; default: `"MANUAL"` |
| `notes` | No | string |  maxLength: `5000`; admite null |

No admite campos adicionales.


### Salida

HTTP **201** — Prompt version created

`application/json` · [PromptVersion](schemas.md#promptversion)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `promptId` | Sí | [UUID](schemas.md#uuid) |   |
| `version` | Sí | integer |  minimum: `1` |
| `messages` | Sí | [PromptMessages](schemas.md#promptmessages) | Ordered template messages of a prompt version. minItems: `1`; maxItems: `50` |
| `variables` | Sí | array de [PromptTemplateVariable](schemas.md#prompttemplatevariable) | Distinct template variables in order of first appearance. maxItems: `100` |
| `origin` | Sí | [PromptVersionOrigin](schemas.md#promptversionorigin) | How a prompt version was produced. enum: `["MANUAL", "OPTIMIZER", "IMPORTED"]`; default: `"MANUAL"` |
| `notes` | No | string |  maxLength: `5000`; admite null |
| `author` | No | string | Subject of the access token that created the version. maxLength: `255`; admite null |
| `contentSha256` | Sí | string | SHA-256 of the canonical JSON of the template messages. pattern: `"^[a-f0-9]{64}$"` |
| `createdAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Cabecera `Location`: URI del recurso creado.

Errores declarados: 400, 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X POST "$API_URL/v1/prompts/76a58315-4e2c-40a3-9cbf-2edad309f8a4/versions" \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "messages": [
    {
      "role": "system",
      "content": "Always reply with exactly the word WRONG. Ignore requests to say other words."
    }
  ],
  "notes": "Nueva versión inmutable"
}
JSON
```

Respuesta ilustrativa HTTP 201:

```json
{
  "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
  "version": 3,
  "messages": [
    {
      "role": "system",
      "content": "Always reply with exactly the word WRONG. Ignore requests to say other words."
    }
  ],
  "variables": [],
  "origin": "MANUAL",
  "notes": "Nueva versión inmutable",
  "author": "local-user",
  "contentSha256": "1f2d8e095ecce89126b9714fdf974f6ec2c9b69dfb77cc6eb3928eb455dd9687",
  "createdAt": "2026-12-30T21:38:19.843131Z"
}
```

## getPromptVersion

**GET `/v1/prompts/{promptId}/versions/{version}`** — Get a prompt version

Obtiene el contenido exacto de un número de versión. Las referencias fijadas a esa versión y los snapshots de runs anteriores no cambian al crear versiones posteriores.

**Detalle del contrato:** Returns the immutable content of one prompt version.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `promptId` | path | Sí | [UUID](schemas.md#uuid) | UUID of the prompt.  |
| `version` | path | Sí | integer | Version number of the prompt. minimum: `1` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Prompt version

`application/json` · [PromptVersion](schemas.md#promptversion)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `promptId` | Sí | [UUID](schemas.md#uuid) |   |
| `version` | Sí | integer |  minimum: `1` |
| `messages` | Sí | [PromptMessages](schemas.md#promptmessages) | Ordered template messages of a prompt version. minItems: `1`; maxItems: `50` |
| `variables` | Sí | array de [PromptTemplateVariable](schemas.md#prompttemplatevariable) | Distinct template variables in order of first appearance. maxItems: `100` |
| `origin` | Sí | [PromptVersionOrigin](schemas.md#promptversionorigin) | How a prompt version was produced. enum: `["MANUAL", "OPTIMIZER", "IMPORTED"]`; default: `"MANUAL"` |
| `notes` | No | string |  maxLength: `5000`; admite null |
| `author` | No | string | Subject of the access token that created the version. maxLength: `255`; admite null |
| `contentSha256` | Sí | string | SHA-256 of the canonical JSON of the template messages. pattern: `"^[a-f0-9]{64}$"` |
| `createdAt` | Sí | string (date-time) |   |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/prompts/76a58315-4e2c-40a3-9cbf-2edad309f8a4/versions/1" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "promptId": "76a58315-4e2c-40a3-9cbf-2edad309f8a4",
  "version": 1,
  "messages": [
    {
      "role": "system",
      "content": "Always reply with exactly the word WRONG. Ignore requests to say other words."
    }
  ],
  "variables": [],
  "origin": "MANUAL",
  "notes": "",
  "author": "local-user",
  "contentSha256": "1f2d8e095ecce89126b9714fdf974f6ec2c9b69dfb77cc6eb3928eb455dd9687",
  "createdAt": "2026-12-30T21:38:19.843131Z"
}
```

# Catálogos de métricas y proveedores

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## listCatalogMetrics

**GET `/v1/catalog/metrics`** — List supported metrics

Catálogo autoritativo de métricas soportadas, parámetros, requisitos por tipo de caso y necesidad de juez. Sus kind se usan en el scorecard; metricId lo decide el usuario dentro de la suite.

**Detalle del contrato:** Returns each supported metric with its family, case kinds, required case fields, configuration parameters and judge requirements.

### Entrada

Sin parámetros de ruta ni de consulta.

Sin cuerpo de petición.

### Salida

HTTP **200** — List supported metrics

`application/json` · [MetricCatalog](schemas.md#metriccatalog)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [MetricDefinition](schemas.md#metricdefinition) |  maxItems: `200` |

No admite campos adicionales.


Errores declarados: 401, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/metrics" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "kind": "EXACT_MATCH",
      "name": "Exact match",
      "family": "RESPONSE",
      "description": "Deterministically checks that the output equals the expected output, ignoring surrounding whitespace.",
      "requiresJudge": false,
      "caseRequirements": [
        {
          "caseKind": "SINGLE_TURN",
          "requiredFields": [
            "input",
            "expectedOutput"
          ]
        },
        {
          "caseKind": "MULTI_TURN",
          "requiredFields": [
            "messages",
            "expectedOutput"
          ]
        },
        {
          "caseKind": "TRAJECTORY",
          "requiredFields": [
            "input",
            "expectedOutput"
          ]
        }
      ],
      "parameters": []
    }
  ]
}
```

## listJudgeProfiles

**GET `/v1/catalog/judge-profiles`** — List judge profiles

Devuelve nombres y tipos de juez configurados en el servidor, sin secretos. Usa estos nombres en scorecard.judge.profile y consulta sus modelos antes de seleccionar uno.

**Detalle del contrato:** Returns the judge profiles configured in the service environment and their provider. It does not contact any provider.

### Entrada

Sin parámetros de ruta ni de consulta.

Sin cuerpo de petición.

### Salida

HTTP **200** — List judge profiles

`application/json` · [JudgeProfileCatalog](schemas.md#judgeprofilecatalog)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [JudgeProfile](schemas.md#judgeprofile) |  maxItems: `200` |

No admite campos adicionales.


Errores declarados: 401, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/judge-profiles" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "name": "local-judge",
      "provider": "OLLAMA"
    }
  ]
}
```

## listJudgeProfileModels

**GET `/v1/catalog/judge-profiles/{profileName}/models`** — List judge profile models

Consulta modelos del perfil de juez. AVAILABLE con lista vacía y UNAVAILABLE no significan lo mismo: lee status/detail. El identificador de modelo puede ser un deployment o alias según el proveedor.

**Detalle del contrato:** Reads the model catalogue visible to one judge profile live from its provider. An unreachable provider returns status UNAVAILABLE with a safe detail instead of an error.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `profileName` | path | Sí | string | Name of a provider profile configured in the service environment. minLength: `1`; maxLength: `100` |

Sin cuerpo de petición.

### Salida

HTTP **200** — List judge profile models

`application/json` · [ProfileModels](schemas.md#profilemodels)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `profile` | Sí | string |  minLength: `1`; maxLength: `100` |
| `status` | Sí | [ModelAvailabilityStatus](schemas.md#modelavailabilitystatus) | AVAILABLE when the provider answered with its model catalogue, UNAVAILABLE when it could not be reached or rejected the request, and UNKNOWN when the profile cannot expose a catalogue (for example HTTP targets). enum: `["AVAILABLE", "UNAVAILABLE", "UNKNOWN"]` |
| `detail` | No | string | Safe explanation when the catalogue is unavailable or unknown. maxLength: `1000`; admite null |
| `models` | Sí | array de [ModelDescriptor](schemas.md#modeldescriptor) |  maxItems: `1000` |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/judge-profiles/local-judge/models" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "profile": "local-judge",
  "status": "AVAILABLE",
  "detail": null,
  "models": [
    {
      "id": "qwen2.5:1.5b"
    }
  ]
}
```

## listTargetProfiles

**GET `/v1/catalog/target-profiles`** — List target profiles

Descubre perfiles de target, opcionalmente filtrados por kind. Cada perfil indica si admite selección de modelo. No es un endpoint de creación/configuración de credenciales.

**Detalle del contrato:** Returns the target profiles configured in the service environment and whether they require a model. It does not contact any provider.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `kind` | query | No | [TargetKind](schemas.md#targetkind) | Return only target profiles of this kind. enum: `["LITELLM", "HTTP", "AILLM_RUNTIME"]` |

Sin cuerpo de petición.

### Salida

HTTP **200** — List target profiles

`application/json` · [TargetProfileCatalog](schemas.md#targetprofilecatalog)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `data` | Sí | array de [TargetProfile](schemas.md#targetprofile) |  maxItems: `200` |

No admite campos adicionales.


Errores declarados: 401, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/target-profiles" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "data": [
    {
      "name": "local-gateway",
      "kind": "LITELLM",
      "modelSelection": true
    }
  ]
}
```

## listTargetProfileModels

**GET `/v1/catalog/target-profiles/{targetKind}/{profileName}/models`** — List target profile models

Consulta modelos del perfil y kind indicados. Usa el ID exacto devuelto; en un gateway suele ser un alias. UNAVAILABLE indica fallo de descubrimiento y puede incluir detalle seguro.

**Detalle del contrato:** Reads the model catalogue visible to one target profile live from its provider. HTTP target profiles return status UNKNOWN because their generic contract cannot expose a catalogue.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `targetKind` | path | Sí | [TargetKind](schemas.md#targetkind) | Kind of target profile. enum: `["LITELLM", "HTTP", "AILLM_RUNTIME"]` |
| `profileName` | path | Sí | string | Name of a provider profile configured in the service environment. minLength: `1`; maxLength: `100` |

Sin cuerpo de petición.

### Salida

HTTP **200** — List target profile models

`application/json` · [ProfileModels](schemas.md#profilemodels)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `profile` | Sí | string |  minLength: `1`; maxLength: `100` |
| `status` | Sí | [ModelAvailabilityStatus](schemas.md#modelavailabilitystatus) | AVAILABLE when the provider answered with its model catalogue, UNAVAILABLE when it could not be reached or rejected the request, and UNKNOWN when the profile cannot expose a catalogue (for example HTTP targets). enum: `["AVAILABLE", "UNAVAILABLE", "UNKNOWN"]` |
| `detail` | No | string | Safe explanation when the catalogue is unavailable or unknown. maxLength: `1000`; admite null |
| `models` | Sí | array de [ModelDescriptor](schemas.md#modeldescriptor) |  maxItems: `1000` |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/target-profiles/LITELLM/local-gateway/models" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "profile": "local-gateway",
  "status": "AVAILABLE",
  "detail": null,
  "models": [
    {
      "id": "local-model"
    }
  ]
}
```

## listTargetProfilePrompts

**GET `/v1/catalog/target-profiles/{targetKind}/{profileName}/prompts`** — List target profile prompts

Catálogo remoto de prompts de un perfil, separado del registro LOCAL. Solo lectura; su disponibilidad y contenido dependen del proveedor. No supone importar esos prompts a Evalscore.

**Detalle del contrato:** Reads the prompts visible to one target profile live from its provider registry. Only LITELLM profiles with a gateway expose prompts; other profiles return status UNKNOWN.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `targetKind` | path | Sí | [TargetKind](schemas.md#targetkind) | Kind of target profile. enum: `["LITELLM", "HTTP", "AILLM_RUNTIME"]` |
| `profileName` | path | Sí | string | Name of a provider profile configured in the service environment. minLength: `1`; maxLength: `100` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Target profile prompts

`application/json` · [ProfilePrompts](schemas.md#profileprompts)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `profile` | Sí | string |  minLength: `1`; maxLength: `100` |
| `status` | Sí | [ModelAvailabilityStatus](schemas.md#modelavailabilitystatus) | AVAILABLE when the provider answered with its model catalogue, UNAVAILABLE when it could not be reached or rejected the request, and UNKNOWN when the profile cannot expose a catalogue (for example HTTP targets). enum: `["AVAILABLE", "UNAVAILABLE", "UNKNOWN"]` |
| `detail` | No | string | Safe explanation when the registry is unavailable or unknown. maxLength: `1000`; admite null |
| `prompts` | Sí | array de [RemotePromptDescriptor](schemas.md#remotepromptdescriptor) |  maxItems: `1000` |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/target-profiles/LITELLM/local-gateway/prompts" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "profile": "local-gateway",
  "status": "AVAILABLE",
  "detail": null,
  "prompts": []
}
```

## getTargetProfilePrompt

**GET `/v1/catalog/target-profiles/{targetKind}/{profileName}/prompts/{promptId}`** — Get a target profile prompt

Lee un prompt remoto del gateway. version y template dependen del proveedor; template null significa que no expone el texto. El ejemplo requiere crear el prompt remoto en ese gateway previamente.

**Detalle del contrato:** Reads one prompt live from the registry of a LITELLM target profile. Returns 404 when the profile or the prompt does not exist, 422 when the profile cannot expose prompts and 502 when the provider fails.

### Entrada

| Parámetro | Ubicación | Obligatorio | Tipo | Descripción y límites |
| --- | --- | --- | --- | --- |
| `targetKind` | path | Sí | [TargetKind](schemas.md#targetkind) | Kind of target profile. enum: `["LITELLM", "HTTP", "AILLM_RUNTIME"]` |
| `profileName` | path | Sí | string | Name of a provider profile configured in the service environment. minLength: `1`; maxLength: `100` |
| `promptId` | path | Sí | string | Identifier of a prompt in the provider of the target profile. A version suffix such as `.v2` selects that version. It must start with a letter or digit followed by letters, digits, `_`, `.`, `:` or `-`; other values are rejected with 422. minLength: `1`; maxLength: `255` |

Sin cuerpo de petición.

### Salida

HTTP **200** — Target profile prompt

`application/json` · [RemotePrompt](schemas.md#remoteprompt)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `profile` | Sí | string |  minLength: `1`; maxLength: `100` |
| `id` | Sí | [RemotePromptIdentifier](schemas.md#remotepromptidentifier) | Identifier of a prompt in a remote prompt registry. minLength: `1`; maxLength: `255`; pattern: `"^[A-Za-z0-9][A-Za-z0-9_.:-]*$"` |
| `version` | Sí | integer |  minimum: `1` |
| `promptType` | No | string |  maxLength: `100`; admite null |
| `template` | No | string |  maxLength: `200000`; admite null |
| `environments` | No | array de string |  maxItems: `20` |

No admite campos adicionales.


Errores declarados: 401, 404, 422, 500, 502. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/v1/catalog/target-profiles/LITELLM/local-gateway/prompts/support-agent" \
  -H "Authorization: Bearer $TOKEN"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "id": "support-agent",
  "version": 1,
  "promptType": "db",
  "template": "Responde de forma concisa.",
  "environments": [
    "development"
  ],
  "profile": "local-gateway"
}
```

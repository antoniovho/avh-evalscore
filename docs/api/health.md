# Salud del servicio

[Índice](index.md) · [Convenciones y preparación](README.md)

Los IDs son ilustrativos: sustitúyelos por recursos de tu instalación.
Los ejemplos son independientes; para una secuencia ejecutable usa
[el recorrido completo](../backend-walkthrough.md). Las descripciones se conservan
en su idioma original. Los campos anidados enlazan con su definición completa.

## getLiveness

**GET `/health/live`** — Liveness probe

Comprueba que el proceso responde. No requiere Bearer y no certifica que todas las dependencias ni proveedores estén disponibles. Úsalo como prueba de vida, no de calidad de modelos.

**Detalle del contrato:** Reports that the process is running. It does not check dependencies.

### Entrada

Sin parámetros de ruta ni de consulta.

Sin cuerpo de petición.

### Salida

HTTP **200** — The process is running

`application/json` · [Health](schemas.md#health)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `status` | Sí | [HealthStatus](schemas.md#healthstatus) |  enum: `["UP", "DOWN"]` |
| `checks` | Sí | array de [HealthCheck](schemas.md#healthcheck) |  maxItems: `20` |

No admite campos adicionales.


Errores declarados: ninguno. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/health/live"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "status": "UP",
  "checks": []
}
```

## getReadiness

**GET `/health/ready`** — Readiness probe

Comprueba preparación del servicio y sus checks. Un 200 indica listo; un 503 indica que alguna dependencia necesaria no está preparada. No sustituye una prueba funcional de cada proveedor.

**Detalle del contrato:** Reports whether the service can serve requests. It checks the database and returns 503 when a dependency is down. Check details never include connection data or secrets.

### Entrada

Sin parámetros de ruta ni de consulta.

Sin cuerpo de petición.

### Salida

HTTP **200** — The service is ready

`application/json` · [Health](schemas.md#health)

| Campo | Obligatorio | Tipo | Significado y límites |
| --- | --- | --- | --- |
| `status` | Sí | [HealthStatus](schemas.md#healthstatus) |  enum: `["UP", "DOWN"]` |
| `checks` | Sí | array de [HealthCheck](schemas.md#healthcheck) |  maxItems: `20` |

No admite campos adicionales.


Errores declarados: 503. Véase [errores comunes](README.md#errores).

### Ejemplo completo

```bash
curl --fail-with-body -sS -X GET "$API_URL/health/ready"
```

Respuesta ilustrativa HTTP 200:

```json
{
  "status": "UP",
  "checks": [
    {
      "name": "database",
      "status": "UP"
    }
  ]
}
```

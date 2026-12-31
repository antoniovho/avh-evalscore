# Instalación, arranque y operación

[Volver a la guía](user-guide.md)

## Elegir una modalidad

| Modalidad | Comando desde la raíz | Uso |
| --- | --- | --- |
| Backend con PostgreSQL | `make up` | API y migraciones, sin frontend ni modelo local |
| Aplicación completa | `make web` | API, PostgreSQL, migraciones y frontend |
| Proveedores de demo | `make demo` | Añade Ollama y LiteLLM; descarga modelo la primera vez |
| Todo para las demos web | `docker compose --profile web --profile demo up -d --build --wait` | UI, API y proveedores locales |
| Solo base de datos | `make db` | Backend nativo con uv y frontend con Vite |

La configuración reproducible está en [compose.yaml](../compose.yaml). Para Docker
necesitas Docker Engine/Desktop con Compose v2 y el repositorio clonado. Para desarrollo
nativo, instala las versiones de [`.tool-versions`](../.tool-versions): Python 3.12.12,
uv 0.10.6, Node 22.23.2 y pnpm 10.24.0. `make`, `curl` y, para el recorrido de API,
`jq` también se utilizan. La demo CPU necesita espacio para las imágenes y el modelo;
los tiempos dependen del equipo. No requiere una clave de un proveedor comercial.

## Arranque con Docker

Desde la raíz del repositorio:

```bash
docker compose version
make web
curl --fail http://localhost:8080/health/ready
```

Abre <http://localhost:5173>. `make web` espera a PostgreSQL y a las migraciones antes
de arrancar la API; el frontend sirve una compilación de producción con Nginx.
No se llama ningún modelo solo por iniciar la aplicación.

| Servicio | Dirección desde tu equipo | Dentro de Compose |
| --- | --- | --- |
| Frontend | `http://localhost:5173` | `web:8080` |
| API | `http://localhost:8080` | `api:8080` |
| Swagger / ReDoc | `/docs` y `/redoc` de la API | Rutas de la API |
| PostgreSQL | `localhost:55435` | `postgres:5432` |
| LiteLLM (demo) | `http://localhost:4000` | `litellm:4000` |
| Ollama (demo) | Sin puerto publicado por defecto | `ollama:11434` |

El navegador llama a `/api`; Nginx lo reenvía a la API sin ese prefijo. Los clientes
que llaman directamente al backend usan `/v1`, **no** `/api/v1`.

Para probar generación real con el modelo local:

```bash
docker compose --profile web --profile demo up -d --build --wait
make seed
```

`make seed` crea y ejecuta datos de demostración, incluidos optimización y trazas.
Puede tardar bastantes minutos; no lo confundas con una carga instantánea de fixtures.
El modelo por defecto es `qwen2.5:1.5b`. Para cambiarlo, usa el mismo `DEMO_MODEL`
al levantar los servicios y al ejecutar las demos que lo utilizan:

```bash
DEMO_MODEL=qwen2.5:1.5b docker compose --profile web --profile demo up -d --build --wait
```

Los perfiles son `local-gateway`/`local-model` para target y `local-judge` con el nombre
real de Ollama para judge. No confundas el alias del gateway con el modelo del juez.

## Desarrollo nativo: backend y frontend

### 1. PostgreSQL

Si la pila completa estaba levantada, detén los procesos que ocupan 8080 y 5173;
no borres volúmenes:

```bash
docker compose stop web api
make db
```

### 2. Backend, terminal A

Desde la raíz entra en `code/`. La configuración de abajo usa solo la base local y
mock auth; los perfiles vacíos permiten arrancar y utilizar evaluación offline con
métricas deterministas. Para llamadas activas configura proveedores después.

```bash
cd code
uv sync --locked --extra dev
export DATABASE_HOST=127.0.0.1
export DATABASE_PORT=55435
export DATABASE_NAME=evalscore
export DATABASE_USER=postgresqldba
export DATABASE_PASSWORD=admin
export AUTH_MOCK_ENABLED=true
export AUTH_MOCK_SUBJECT=local-user
export PROVIDERS_LITELLM_PROFILES='{}'
export PROVIDERS_JUDGE_PROFILES='{}'
export PROVIDERS_HTTP_TARGET_PROFILES='{}'
export PROVIDERS_AILLM_RUNTIME_PROFILES='{}'
export CORS_ALLOWED_ORIGINS='["http://localhost:5173","http://127.0.0.1:5173"]'
uv run alembic upgrade head
uv run uvicorn evalscore.main:create_application --factory --host 127.0.0.1 --port 8080
```

También puedes mantener estos ajustes en `code/.env` (no lo subas a Git). El proceso
carga ese archivo y respeta las variables ya exportadas. [`.env.example`](../code/.env.example)
explica los perfiles, pero contiene placeholders y auth real: copiarlo no basta para
una demo sin OIDC. Alembic debe ejecutarse antes de arrancar: la aplicación no crea
ni migra tablas automáticamente. Los workers de runs, arena y optimización se inician
en el ciclo de vida de la API; no hay un comando de worker separado.

El servidor generado ya está versionado en el repositorio; no hace falta publicar
una release nueva del contrato para arrancar una revisión. Si cambias el contrato,
sigue el proceso de generación de [code/README.md](../code/README.md).

### 3. Frontend, terminal B

```bash
cd web
pnpm install --frozen-lockfile
pnpm dev
```

Abre la URL que imprime Vite, normalmente <http://127.0.0.1:5173>. El proxy de desarrollo
reenvía `/api` a `http://127.0.0.1:8080`. Debe estar libre el puerto 5173; no ejecutes
Nginx Compose y Vite en ese puerto a la vez. Para comprobar la compilación:

```bash
pnpm build
pnpm preview --port 4173
```

`preview` se utiliza en las pruebas con peticiones interceptadas; no sustituye el
proxy Nginx de producción. Para probar contra la API real usa `pnpm dev` o `make web`.

### 4. Proveedores para desarrollo nativo

Si LiteLLM de la demo sigue levantado en 4000, el backend nativo puede apuntarlo así:

```bash
export PROVIDERS_LITELLM_PROFILES='{"local-gateway":{"api_key":"sk-local-demo","api_base":"http://127.0.0.1:4000"}}'
```

Reinicia la API para aplicar cambios. Ollama de Compose no publica 11434 por defecto;
no uses `http://ollama:11434` desde el host. Para disponer de un juez sin cambiar la red,
puedes usar LiteLLM como juez con el alias `local-model`:

```bash
export PROVIDERS_JUDGE_PROFILES='{"local-judge":{"provider":"LITELLM","api_key":"sk-local-demo","api_base":"http://127.0.0.1:4000"}}'
```

En este caso selecciona `local-model` como modelo del juez. Las demos con valores por
defecto están preparadas para la pila Compose, donde el juez usa Ollama directamente.
Para otros proveedores, configura las estructuras discriminadas de
[config.py](../code/evalscore/config.py) y consulta el catálogo antes de crear suites.
Las credenciales permanecen en el servidor; la UI recibe nombres de perfiles.

## Autenticación y despliegue fuera de local

Compose habilita `AUTH_MOCK_ENABLED=true` exclusivamente para desarrollo: exige
sintaxis Bearer pero no valida el token y usa un sujeto común. Fuera de local:

1. Deshabilita mock y configura `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_JWKS_URL`.
2. Registra un cliente SPA público con Authorization Code + PKCE en el proveedor;
   no pongas un client secret en el navegador.
3. Monta un `/config.json` propio en `/usr/share/nginx/html/config.json` del frontend:

```json
{
  "apiBaseUrl": "/api",
  "auth": {
    "mode": "oidc",
    "authority": "https://identity.example.org/realms/evalscore",
    "clientId": "evalscore-web",
    "scope": "openid profile"
  }
}
```

4. Registra como redirect URI el origen de la UI seguido de `/`, configura HTTPS
   y asegúrate de que el token tenga issuer/audience compatibles con la API.
5. Si frontend y API están en orígenes diferentes, usa la URL real en `apiBaseUrl`
   y configura `CORS_ALLOWED_ORIGINS` en la API. CORS permite al navegador enviar la
   petición; no concede permisos ni crea endpoints PUT/DELETE que no existan.
6. Ejecuta migraciones como job previo y suministra secretos/perfiles mediante tu
   plataforma. Verifica inicio/cierre de sesión y renovación en ese despliegue.

La clave opcional `AUTH_INGESTION_API_KEY` autoriza solo POST de trazas mediante
`X-Evalscore-Ingestion-Key`, no lecturas ni runs. Véase [ingesta](trace-import.md).

## Comprobaciones y pruebas

```bash
# Desde la raíz
curl --fail http://localhost:8080/health/live
curl --fail http://localhost:8080/health/ready
docker compose --profile web --profile demo ps -a
docker compose logs --tail=100 api migrate web

# Backend, desde code/
uv run pytest tests/unit

# Frontend, desde web/
pnpm verify
pnpm exec playwright install chromium
pnpm test:e2e
```

`pnpm verify` ejecuta lint, unitarios, tipos y build; E2E usa ese build. Los E2E normales
utilizan fixtures, las demos `test:live:*` acceden a la API real. Desde `web/`:

```bash
WEB_SMOKE_WRITE=1 pnpm test:live:all
```

Para integración PostgreSQL, crea **una base separada** terminada en `_test`:

```bash
# Desde la raíz; ejecutar CREATE DATABASE solo si no existe
docker compose exec -T postgres createdb -U postgresqldba evalscore_test
cd code
export EVALSCORE_RUN_DB_INTEGRATION=1
export EVALSCORE_INTEGRATION_DATABASE_URL='postgresql+asyncpg://postgresqldba:admin@127.0.0.1:55435/evalscore_test'
make integration
```

Las fixtures crean y eliminan el esquema de esa base; no apuntes a datos que quieras
conservar. Root `make verify` comprueba backend, no frontend. Para validar también
la referencia de API y sus ejemplos, desde la raíz:

```bash
code/.venv/bin/python docs/scripts/build_api_reference.py --check
```

## Parar, actualizar y diagnosticar

`make down` detiene los perfiles web y demo, conservando los volúmenes. `make clean`
**borra** base y modelos: úsalo solo para reiniciar deliberadamente los datos locales.
No hace falta borrar volúmenes para actualizar código: vuelve a ejecutar `make web`
o el comando Compose completo con `--build --wait`.

| Problema | Acción |
| --- | --- |
| Puerto ocupado | Detén la instancia duplicada o cambia `WEB_PORT`, `API_PORT`, `POSTGRES_PORT`, `LITELLM_PORT` en Compose |
| API 502 tras recreación | Espera health ready; consulta logs de API y migraciones |
| API no arranca | Revisa variables de DB, auth y perfiles; no pegues secretos en incidencias |
| Modelos no aparecen | Comprueba `litellm`, `ollama-pull` y `/v1/catalog/.../models` |
| API nativa no llega a Ollama | `ollama` es DNS interno de Docker; usa el gateway publicado o una URL accesible |
| Error 429 en demos | Espera 60 segundos y evita baterías concurrentes con el mismo usuario |
| `pytest-rerunfailures` en sandbox | El proyecto deshabilita su plugin con `-p no:rerunfailures`; no altera assertions ni omite tests |
| Catálogo de costes LiteLLM sin red | Puede intentar actualizarse; comprueba el error concreto. No equivale por sí solo a un fallo de evaluación |

Si cambias puertos, ajusta también los proxies: el Nginx de Compose usa el puerto
interno de API; Vite usa 8080 del host. Usa `WEB_SMOKE_ORIGIN` para indicar otro origen
a las demos. Los perfiles comerciales pueden generar costes reales; los ejemplos
incluidos se ejecutaron con proveedores locales.

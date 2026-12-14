# AVH Evalscore PostgreSQL Development Environment

This Compose package runs the PostgreSQL database required by Evalscore in a
local development environment. The schema is created by the Alembic migrations
in `code/migrations/`, applied with `make migrate` from `code/`.

## Start the database

From this directory:

```bash
docker compose up -d
docker compose ps
```

PostgreSQL is available at `localhost:55435` by default.

| Setting | Value |
| --- | --- |
| Database | `evalscore` |
| User | `postgresqldba` |
| Password | `admin` |
| Application schema | `avh_evalscore_v1` |

The host port can be changed without editing the Compose file:

```bash
POSTGRES_PORT=55436 docker compose up -d
```

Configure the application local environment with the same connection values:

```dotenv
DATABASE_HOST=localhost
DATABASE_PORT=55435
DATABASE_NAME=evalscore
DATABASE_USER=postgresqldba
DATABASE_PASSWORD=admin
```

Create or update the schema from `code/`:

```bash
make migrate
```

You can verify the tables with:

```bash
docker compose exec postgres psql -U postgresqldba -d evalscore \
  -c '\\dt avh_evalscore_v1.*'
```

## Reset

To discard local data and recreate the schema:

```bash
docker compose down --volumes
docker compose up -d
cd ../.. && make migrate
```

## Production note

The credentials above are for local development only. Deployments must provide
their database endpoint and credentials through the platform secret mechanism,
never through this Compose file.

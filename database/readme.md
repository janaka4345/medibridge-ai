# Database (local infrastructure)

Docker Compose stack for local development: **PostgreSQL 18 with pgvector**, plus **pgAdmin** for browsing data. Additional services (Qdrant, Neo4j, MinIO, Redis, Postgres MCP) are defined but commented out—uncomment them in `docker-compose-pgvector-latest.yml` when needed.

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2)
- Ports available on the host (defaults below)

## Quick start

```bash
cd database
cp .env.sample .env.local
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml up -d
```

Verify Postgres is healthy:

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml ps
```

## Configuration

Copy `.env.sample` to `.env.local` and adjust values. **Do not commit `.env.local`** (it is gitignored).

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_USER` | `admin` | Database superuser |
| `POSTGRES_PASSWORD` | `template_db_dev_password` | Database password |
| `POSTGRES_DB` | `template_db` | Database name |
| `POSTGRES_PORT` | `5432` | Host port for Postgres |
| `PGADMIN_DEFAULT_EMAIL` | `admin@admin.com` | pgAdmin login email |
| `PGADMIN_DEFAULT_PASSWORD` | `admin` | pgAdmin login password |
| `PGADMIN_PORT` | `5050` | Host port for pgAdmin |
| `POSTGRES_MCP_PORT` | `8001` | Host port for Postgres MCP SSE (`/sse`) |

Optional-service variables (`QDRANT_*`, `NEO4J_*`, `MINIO_*`, `REDIS_*`, etc.) are documented in `.env.sample` for when you enable those services in the compose file.

## Services

### PostgreSQL (pgvector)

- **Image:** `pgvector/pgvector:pg18`
- **URL (from host):** `postgresql://admin:template_db_dev_password@127.0.0.1:5432/template_db` (prefer `127.0.0.1` over `localhost` on Windows to avoid IPv6 connect hangs)
- **URL (from other containers):** `postgresql://admin:template_db_dev_password@postgres:5432/template_db`

Data is stored in the `postgres_data` Docker volume.

### pgAdmin

- **URL:** http://localhost:5050
- **Login:** values from `PGADMIN_DEFAULT_EMAIL` / `PGADMIN_DEFAULT_PASSWORD`
- The Postgres server is pre-registered on startup via `servers.json.template` (credentials injected from `.env.local`).

### Optional services (disabled by default)

Uncomment the relevant blocks in `docker-compose-pgvector-latest.yml`, then recreate the stack:

| Service | Default port | Notes |
|---------|--------------|-------|
| Postgres MCP | `8001` | SSE at `http://localhost:8001/sse` |
| Qdrant | `6333` | Vector store |
| Neo4j | `7474` (HTTP), `7687` (Bolt) | Graph database |
| MinIO | `9000` (API), `9001` (console) | S3-compatible storage |
| Redis | `6379` | Cache / Celery broker |
| RedisInsight | `5540` | Redis UI |

Align `backend/.env.local` with any optional services you enable—see `backend/.env.sample` for connection strings.

## Backend integration

After Postgres is running, point the FastAPI backend at the same credentials:

```bash
# backend/.env.local
DATABASE_URL=postgresql+psycopg://admin:template_db_dev_password@127.0.0.1:5432/template_db
```

Then apply migrations from `backend/`:

```bash
cd backend
uv run alembic upgrade head
```

## Common commands

Start (detached):

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml up -d
```

Stop (keep data):

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml down
```

Stop and **delete all volumes** (full reset):

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml down -v
```

View logs:

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml logs -f postgres
```

Connect with `psql` inside the container:

```bash
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml exec postgres \
  psql -U admin -d template_db
```

## Files

| File | Purpose |
|------|---------|
| `docker-compose-pgvector-latest.yml` | Compose stack definition |
| `.env.sample` | Environment template (copy to `.env.local`) |
| `servers.json.template` | pgAdmin server preset (templated at container start) |

## Troubleshooting

**Port already in use** — Change `POSTGRES_PORT` or `PGADMIN_PORT` in `.env.local` and update `DATABASE_URL` in `backend/.env.local` to match.

**Backend cannot connect** — Ensure the stack is up (`docker compose … ps`), credentials match between `database/.env.local` and `backend/.env.local`, and you use `localhost` from the host (not `postgres`).

**Fresh database** — Run `down -v` to remove volumes, then `up -d` again. Re-run `uv run alembic upgrade head` in `backend/`.

**pgAdmin shows no server** — Restart the pgAdmin container after changing Postgres credentials in `.env.local`; the server entry is generated from `servers.json.template` on start.


# optional 
docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml up -d

docker compose --env-file .env.local -f docker-compose-pgvector-latest.yml down -v 
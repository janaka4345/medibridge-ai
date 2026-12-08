# MediBridge AI

Conversational **Doctor Discovery**, channeling information, and catalog governance platform for Sri Lanka.

MediBridge AI helps a **Patient** move from an ordinary-language health concern to a transparent, sourced shortlist of relevant doctors and **Published Schedules** across Sri Lankan hospitals—while enforcing deterministic clinical safety guardrails and clinician-governed specialty mappings.

> [!IMPORTANT]
> **Non-Diagnostic Platform:** MediBridge AI provides **Specialty Navigation** and sourced **Published Schedules** (carrying provenance and freshness metadata, never a guarantee of live slot availability). It does **not** provide medical diagnoses, clinical advice, or live appointment booking. Emergency inputs trigger a deterministic **Safety Gate** that fails closed and directs the user to **1990 Suwa Seriya** or the nearest **ETU**.

---

## Key Capabilities & Roles

| Role | Capabilities |
| :--- | :--- |
| **Patient** / **Guest Session** | Describe health concerns in ordinary language, review inline **Structured Intake** and **Specialty Navigation** with uncertainty and general-physician fallbacks, browse the doctor directory with PostGIS proximity search, and view **Verified Profiles** and **Published Schedules**. Unauthenticated **Guest Sessions** run with a signed HTTP-only cookie (`24h` TTL) and optional ownership transfer upon sign-in. |
| **Catalog Administrator** | Manage doctor, hospital, specialty, and **Data Source** records (`/admin/catalog`), dispatch **Crawl Runs**, and review **Staged Changes** with computed diffs and duplicate candidates before publication (`/admin/ingestion`). |
| **Clinical Reviewer** | Author, review, and approve immutable, versioned **Clinical Rulesets**—covering deterministic red-flag safety rules, symptom-to-specialty mappings, and emergency escalation copy (`/clinical/review`). |
| **Platform Operator** | Monitor deployments, infrastructure health, CI/CD pipelines, and security posture without routine access to clinical or patient content. |

---

## Architecture Overview

MediBridge AI is organized as a monorepo with a FastAPI modular monolith (`apps/api`), a React SPA (`apps/web`), and an isolated Celery + Scrapy ingestion worker (`apps/crawler`).

```mermaid
flowchart LR
    Patient["Patient / Admin / Reviewer"] -->|"HTTPS"| Edge["Caddy / Nginx"]
    Edge --> Web["apps/web\nReact 19 + TanStack Router + Clerk"]
    Edge -->|"/api/*"| API["apps/api\nFastAPI Modular Monolith"]

    subgraph API_Modules["apps/api Bounded Modules (Clean Architecture)"]
        direction TB
        Identity["identity\nClerk JWKS + Postgres RBAC + Guest TTL"]
        Safety["safety\nDual-Pass Safety Gate + Clinical Rulesets"]
        Catalog["catalog\nDoctors, Hospitals, Published Schedules"]
        Ingestion["ingestion\nData Sources, Crawl Runs, Staged Changes"]
        Discovery["discovery\nLangGraph StateGraph + Prose Guardrail"]
    end

    API --- API_Modules
    API -->|"SQLAlchemy / AsyncPostgresSaver"| PG[("PostgreSQL 18\nPostGIS + pgvector + pg_trgm")]
    API -->|"Rate limits & Celery dispatch"| Redis[("Redis 8")]
    API -->|"ModelProvider seam"| LLM["OpenAI + LangSmith"]
    Identity -.->|"RS256 JWKS"| Clerk["Clerk Auth"]

    Redis -->|"Celery tasks"| Crawler["apps/crawler\nCelery + Scrapy Worker"]
    Crawler -->|"crawler_writer role\n(ingestion staging only)"| PG
```

### Bounded Modules & Safety Pipeline
- **Clean Architecture (`apps/api`)**: Each of the five bounded modules (`identity`, `safety`, `catalog`, `ingestion`, `discovery`) separates `domain`, `application`, `infrastructure`, and `presentation` layers behind a single public `interface.py` seam, enforced in CI by `import-linter`.
- **Dual-Pass Safety & Discovery (`discovery` + `safety`)**: Conversations execute an explicit LangGraph `StateGraph` (`pass1_safety_gate` → `intake_extract` → `pass2_safety_gate` → bounded `clarify` or `specialty_navigation` → `catalog_search` → `response_synthesis` → `prose_guardrail`) backed by `AsyncPostgresSaver`. LLM outputs are hydrated strictly from PostgreSQL `doctor_id`/`schedule_id` records and scanned by a deterministic prose policy guardrail before streaming to the client.
- **Isolated Ingestion (`apps/crawler`)**: Scrapy spiders run in a separate Celery worker process (avoiding Twisted/`asyncio` loop conflicts) using a least-privilege `crawler_writer` PostgreSQL role restricted to `ingestion` staging tables.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend (`apps/web`)** | React 19, TypeScript, Vite 8, TanStack Router, TanStack Query, Tailwind CSS v4, shadcn/ui, Radix UI, Clerk (`@clerk/react`), Vitest |
| **Backend (`apps/api`)** | Python 3.11+, FastAPI, SQLAlchemy 2 (async + `psycopg`), Alembic, Pydantic Settings, PyJWT (RS256 JWKS), `uv` |
| **AI & Orchestration** | LangGraph, `langgraph-checkpoint-postgres`, OpenAI SDK, LangSmith |
| **Crawler (`apps/crawler`)** | Scrapy, Celery (Redis broker), `httpx`, `psycopg`, Flower (optional dev tool) |
| **Data & Cache** | PostgreSQL 18 (`pgvector`, `PostGIS`, `pg_trgm`), Redis 8 |
| **E2E & Quality** | Playwright, Ruff, Pyright (`standard`), `import-linter`, ESLint, Prettier |
| **CI/CD & Infra** | GitHub Actions, Docker Compose, Caddy, GHCR (`@sha256:` digest deploys), Sigstore, Syft/Grype, AWS EC2 + RDS + SSM |

---

## Repository Layout

```text
.
├── apps/
│   ├── api/                 # FastAPI modular monolith, Alembic migrations, CLI seeders, unit/integration/eval tests
│   ├── crawler/             # Isolated Celery + Scrapy ingestion worker & contract tests
│   └── web/                 # React 19 + Vite + TanStack Router SPA
├── e2e/                     # Playwright end-to-end & Compose smoke tests
├── infra/
│   ├── bootstrap/           # AWS dev infrastructure bootstrap guide
│   ├── docker/              # Postgres (PostGIS + pgvector) init & Caddy config
│   └── scripts/             # SSM deploy & RDS seeding scripts (PowerShell / Bash)
├── docs/
│   ├── adr/                 # Architecture Decision Records (0001–0006)
│   ├── agents/              # Agent workflow & tracker conventions
│   └── seed-guide.md        # Local & AWS Dev RDS seeding instructions
├── compose.yml              # Local & CI full-stack Docker Compose definition
├── compose.dev.yaml         # Hardened AWS dev overlay (Caddy auto-HTTPS, memory limits)
├── compose.published.yaml   # Overlay for testing published GHCR images
├── .env.example             # Root environment template for Docker Compose
└── GLOSSARY.md              # Ubiquitous domain language & terminology rules
```

---

## Getting Started

### Prerequisites

- **Docker & Docker Compose** (for PostgreSQL 18 + PostGIS + pgvector, Redis 8, or full-stack Compose)
- **Python 3.11+** and [`uv`](https://docs.astral.sh/uv/) (tested with `0.6.14` in CI)
- **Node.js 22+** and [`pnpm`](https://pnpm.io/) (`v10`)

### 1. Environment Configuration

Copy the root environment template for Docker Compose:

```bash
cp .env.example .env
```

For host-side `uv run` commands against local Postgres/Redis on `localhost`, also copy the API template:

```bash
cp apps/api/.env.example apps/api/.env
```

Key variables to configure in `.env` / `apps/api/.env`:
- `GUEST_COOKIE_SIGNING_KEY`: Random secret for signing `mb_guest_session` cookies.
- `CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `CLERK_JWKS_URL`, `CLERK_WEBHOOK_SECRET`: Clerk authentication settings (RS256 JWKS verification).
- `OPENAI_API_KEY` & `LANGSMITH_API_KEY`: LLM provider and LangSmith tracing credentials.

> [!NOTE]
> Leave `DATABASE_URL`, `CRAWLER_DATABASE_URL`, and `REDIS_URL` unset in the root `.env` when running full-stack Docker Compose so `compose.yml` uses internal container hostnames (`postgres:5432`, `redis:6379`).

---

### 2. Running the Application

#### Option A: Full Stack with Docker Compose

Build and start `postgres`, `redis`, `api`, `web`, and `crawler`:

```bash
docker compose up -d --build
```

To also start **Flower** (Celery monitoring UI) on port `5555`:

```bash
docker compose --profile dev-tools up -d --build
```

Default local ports:
- **Web SPA**: `http://localhost:3000`
- **API**: `http://localhost:8000` (health check: `http://localhost:8000/healthz`)
- **PostgreSQL**: `localhost:5432`
- **Redis**: `localhost:6379`
- **Flower** (`dev-tools` profile): `http://localhost:5555`

#### Option B: Host-Side Local Development

Start only the database and cache in Docker:

```bash
docker compose up -d --wait postgres redis
```

Then run each service on your host in separate terminals:

1. **API (`apps/api`)**:
   ```bash
   cd apps/api
   uv sync
   uv run alembic upgrade head
   uv run uvicorn app.main:app --reload --port 8000
   ```

2. **Web (`apps/web`)**:
   ```bash
   pnpm --dir apps/web install
   pnpm --dir apps/web dev
   ```

3. **Crawler (`apps/crawler`)** *(optional, for ingestion jobs)*:
   ```bash
   cd apps/crawler
   uv sync
   uv run celery -A crawler.celery_app:celery_app worker --loglevel=info --concurrency=1 --max-tasks-per-child=1
   ```

---

## Database Migrations & Seeding

Apply migrations and run the idempotent full dataset seeder from `apps/api`:

```bash
cd apps/api
uv run alembic upgrade head
uv run python -m app.cli.seed_full
```

`app.cli.seed_full` populates:
- **19** canonical specialties and starter aliases
- **8** Sri Lankan hospitals (Colombo, Kandy, Galle, Negombo) with PostGIS coordinates
- **95** doctors (5 per specialty) with varied SLMC verification statuses (`specialist_verified`, `general_verified`, `unverified_sourced`), affiliations, **Published Schedules**, LKR fees, and freshness metadata
- Default **Clinical Ruleset** (`ruleset_v0_1_0_dev.json`) when no active approved ruleset exists
- **4** v1 hospital **Data Sources** (`durdans`, `ninewells`, `asiri`, and `nawaloka`)

For seeding the private AWS `dev` RDS instance over an AWS SSM tunnel, see [docs/seed-guide.md](docs/seed-guide.md) and the helper scripts in `infra/scripts/seed-dev-rds.ps1` / `infra/scripts/seed-dev-rds.sh`.

---

## Testing, Linting & Quality Gates

All checks below mirror the CI pipeline in [.github/workflows/ci.yml](.github/workflows/ci.yml).

### Backend API (`apps/api`)

```bash
cd apps/api

# Lint, format check, typecheck, and Clean Architecture boundary check
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run lint-imports

# Unit tests (enforces >=90% branch coverage on app.modules.safety.domain)
uv run pytest -m unit --cov=app.modules.safety.domain --cov-branch --cov-report=term-missing --cov-fail-under=90

# Integration tests (requires running postgres + redis)
APP_ENV=test DATABASE_URL=postgresql+psycopg://app_user:app_password@127.0.0.1:5432/medibridge REDIS_URL=redis://127.0.0.1:6379/0 uv run pytest -m integration

# Evaluation tests
APP_ENV=test uv run pytest -m eval
```

### Crawler (`apps/crawler`)

```bash
cd apps/crawler
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest
```

### Frontend (`apps/web`)

```bash
pnpm --dir apps/web run lint
pnpm --dir apps/web run check       # Prettier check
pnpm --dir apps/web run typecheck
pnpm --dir apps/web run test        # Vitest
pnpm --dir apps/web run build
```

### End-to-End (`e2e`)

```bash
pnpm --dir e2e install
pnpm --dir e2e run test             # Full Playwright suite
pnpm --dir e2e run test:smoke       # @smoke subset
pnpm --dir e2e run test:compose     # Compose-backed E2E runner
```

---

## CI/CD & Deployment

On pull requests and pushes to `main`, [.github/workflows/ci.yml](.github/workflows/ci.yml) runs:
1. **Backend & Frontend Gates**: `ruff`, `pyright`, `import-linter`, `pytest` (`unit`, `integration`, `eval`), `eslint`, `prettier`, `tsc`, `vitest`, and `vite build`.
2. **Immutable Image Publishing (`main`)**: Builds and pushes `api`, `web`, and `crawler` images to GitHub Container Registry (`ghcr.io`), attaches keyless Sigstore provenance + SPDX SBOM attestations, and gates on Grype fixable-critical vulnerabilities.
3. **E2E Verification & AWS `dev` Deploy**: Verifies the published Compose stack with Playwright and deploys exclusively by `@sha256:` image digest to AWS `dev` (EC2 + RDS PostgreSQL 18 + Caddy auto-HTTPS + SSM Parameter Store) via keyless GitHub OIDC and `infra/scripts/deploy-dev-ssm.sh`.

---

## Documentation & ADRs

- **Domain Terminology**: [GLOSSARY.md](GLOSSARY.md)
- **Database Seeding Guide**: [docs/seed-guide.md](docs/seed-guide.md)
- **AWS Dev Bootstrap**: [infra/bootstrap/README.md](infra/bootstrap/README.md)
- **Architecture Decision Records**:
  - [0001 — Modular Monolith, Clean Architecture, and Isolated Crawler](docs/adr/0001-modular-monolith-clean-architecture.md)
  - [0002 — Clerk Auth, PostgreSQL RBAC, and Guest Session Boundary](docs/adr/0002-clerk-auth-postgres-rbac-and-guest-boundary.md)
  - [0003 — Deterministic Safety Gate, Guardrails, and Clinical Governance](docs/adr/0003-deterministic-safety-gate-guardrails-and-clinical-governance.md)
  - [0004 — Doctor Catalog, PostGIS, and Scrapy Staging Pipeline](docs/adr/0004-doctor-catalog-postgis-and-scrapy-staging-pipeline.md)
  - [0005 — LangGraph Discovery, Streaming, and Eval Seams](docs/adr/0005-langgraph-discovery-streaming-and-eval-seams.md)
  - [0006 — CI/CD Pipeline, GHCR, and AWS Dev Deployment](docs/adr/0006-cicd-pipeline-ghcr-and-aws-dev-deployment.md)

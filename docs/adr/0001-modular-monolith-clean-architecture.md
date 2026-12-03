# Monorepo modular monolith with Clean Architecture and isolated crawler app

MediBridge AI is organized as a monorepo under `apps/` (`apps/api/`, `apps/web/`, `apps/crawler/`) with a root `compose.yml` for local and CI parity. The FastAPI backend (`apps/api/`) is a modular monolith of five bounded modules (`identity`, `safety`, `catalog`, `ingestion`, `discovery`) structured with inward-pointing Clean Architecture layers (`domain`, `application`, `infrastructure`, `presentation`) and a single public `interface.py` seam per module, enforced in CI via `import-linter`. Scrapy crawlers live in a separate `apps/crawler/` process because Scrapy's Twisted reactor conflicts with FastAPI's `asyncio` event loop, and admin endpoints stay inside the module that owns the data rather than in a cross-cutting `admin` module.

## Considered Options

- **Microservices from day one**: Rejected because v1 is a small team shipping to `dev` only; premature network boundaries add deployment and debugging overhead without scaling benefits.
- **Flat technical-layer FastAPI app (`models/`, `routers/`, `services/`) + separate `admin` module**: Rejected because domain knowledge scatters across folders and a cross-cutting `admin` module would couple directly to every domain's persistence models.
- **In-process Scrapy inside `apps/api/`**: Rejected because Twisted's reactor cannot coexist cleanly with FastAPI's `asyncio` event loop and crawl failures/retries should remain isolated from Patient-facing traffic.

## Consequences

- Every cross-module call in `apps/api/` must go through the target module's `interface.py` returning domain DTOs; ORM models remain private to `infrastructure/`.
- `apps/api/` avoids shallow pass-through abstractions for simple CRUD by keeping files flat inside each layer and only introducing `Protocol` seams where at least two real adapters exist (e.g., Postgres vs. in-memory fake, OpenAI vs. fake LLM, Clerk vs. test auth).
- Future v2 pillars plug in without refactoring v1 modules: `records` (Pillar B) and `imaging` (Pillar C) add new modules behind optional seams in `discovery`, and Pillar D adds a peer `apps/mcp-server/` app consuming `catalog`'s public read-only contract.

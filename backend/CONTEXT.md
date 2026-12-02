# Backend API

FastAPI application context: auth, chat, and (planned) deep-research vertical slices. Shared contract for both frontends.

## Language

### Deep research

**Research Project**:
A durable, user-owned container for one research effort — clarify/verify conversation, the current brief, Research Runs, and Documents. Same project across revise-brief and re-run. No product status machine of its own; UI phase is derived from the current Brief and latest Run. Its current final report is the final Document of the latest completed Research Run (if any); Documents from earlier Runs remain part of the project. Owned by exactly one User; Messages, Briefs, Runs, and Documents are owned through the Project (no sharing in v1).
_Avoid_: Thread, chat, session, job (for this aggregate)

**Message** (research):
One turn in a Research Project's clarify/verify conversation (role + content), stored in research-owned Postgres tables — not chat `threads`/`messages`.
_Avoid_: Thread message, chat message (for this slice)

**Research Brief**:
A versioned, project-owned handoff contract for what research should do (scope, questions, constraints) and which Report Theme pack the HTML shell will use. A Research Project points at its current Brief; each Research Run pins the Brief version it executed. Status per version: `draft` → `pending_verification` → `accepted` (then `superseded` when a newer version becomes current).
_Avoid_: Prompt, query, request (for the accepted contract); treating the last Message as the brief

**Report Theme**:
A closed pack enum on a Research Brief (`neutral`, `policy`, `clinical`, `technical`, `financial`, `environmental`, `cultural`) that selects curated CSS color tokens for the research HTML shell. Scoping proposes; the server validates (fallback `neutral`); Accept freezes it with that Brief version. Does not change shared typography or layout chrome.
_Avoid_: Theme (alone), skin, palette (as the domain noun); model-invented ad-hoc colors; per-run theme independent of the Brief

**Research Run**:
One Celery-backed execution of an accepted Research Brief for a Research Project. Owns the pollable status machine (`queued` → `running` → `completed` | `failed` | `timed_out`) and the MinIO key namespace for that execution's artifacts. Pins exactly one Brief version. At most one Run per Project may be active (`queued` or `running`) at a time; while one is active, Scoping writes on that Project are frozen (clarify/verify turns, Accept, revise-brief) — reads stay allowed. The next Run is created only after a terminal status and a later Accept.
_Avoid_: Job, task, Celery task (as the domain noun); Thread; concurrent overlapping Runs on one Project

**Document**:
A Postgres registry row for a product-facing research HTML artifact (final report or intermediate report) the owner can list and open. Holds metadata plus a MinIO object key; bytes live in MinIO only; API access goes through ownership checks on the owning Project. Belongs to exactly one Research Run. Registered when the worker publishes each artifact (including while a run is still in progress). Survives later re-runs on the same Project — not superseded or removed when a newer Run publishes its own Documents. Not every MinIO key under a run is a Document — only registered ones.
_Avoid_: File, blob, MinIO object (as the domain noun); treating unregistered object keys as user-visible documents; Document version / superseded status (versioning is via Research Run)


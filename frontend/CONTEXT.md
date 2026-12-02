# Web (SPA) — frontend-react

Vite + React client-only app for Deep Agent Chat. No SSR.

## Relationship

- Standalone from `frontend/` (Next.js SSR). Duplicate UI/feature code intentionally; do not share source.
- Shared contract: FastAPI HTTP API only (`CONTEXT-MAP.md`).

## Product

- `/` — landing
- `/chat` — threads + streaming chat (AI SDK UI message protocol)
- `/research` — research project list / create
- `/research/:projectId` — project shell with clarify/verify composer; Accept CTA when Brief is `pending_verification`; Accept enqueues a Run and the shell polls Run status

## Env

- `VITE_API_URL` — backend origin, default `http://localhost:8000` when unset (see `.env.example`).

## Dev user

Hardcoded development user UUID matches the Next app so local threads/messages are interchangeable.

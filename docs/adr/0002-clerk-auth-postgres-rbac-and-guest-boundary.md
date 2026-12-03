# Clerk authentication with PostgreSQL RBAC and TTL-scoped guest boundary

MediBridge AI uses Clerk strictly as an authentication identity provider (RS256 JWKS verification in FastAPI with `iss`, `exp`, and `azp` checks) while keeping PostgreSQL as the sole RBAC source of truth inside the `identity` module, with zero health data, consent records, or application roles ever stored in Clerk metadata. Unauthenticated **Guest Sessions** bind consent, dual-bucket rate limits, and short-lived conversation state to a PostgreSQL `guest_sessions` row and signed HTTP-only `mb_guest_session` cookie; guest `discovery_threads` and LangGraph `AsyncPostgresSaver` checkpoints are persisted server-side with a 24-hour TTL, automatically purged on expiry by a scheduled Celery Beat task (`adelete_thread` + row deletion), and transferred atomically to the **Patient**'s account only if they explicitly opt in upon signing in.

## Considered Options

- **Store RBAC roles in Clerk `publicMetadata` / custom JWT claims**: Rejected because it couples authorization and separation-of-duties invariants to Clerk dashboard state, delays role revocation until token expiry, and complicates local/CI testing without live Clerk credentials.
- **Browser-only `sessionStorage` with zero server-side guest persistence**: Initially considered, then superseded once `AsyncPostgresSaver` and Celery + Redis were adopted (ADR-0004 / Ticket 08), because server-side 24h-TTL persistence lets a single compiled LangGraph workflow serve both signed-in **Patients** and **Guest Sessions** and makes opt-in sign-in transfer an atomic ownership update without checkpoint re-seeding.
- **UI-only disclaimer banner in `localStorage`**: Rejected because client-only gates can be bypassed and provide no auditable proof of versioned non-diagnostic consent before health context is processed.

## Consequences

- Every authenticated request resolves internal `User` (`status = active`) and active roles from PostgreSQL (with JIT `Patient` provisioning on first login and immediate rejection on `deactivated` status via Svix-verified Clerk `user.deleted` webhook).
- Separation of duties is enforced in both the `identity` domain layer and PostgreSQL: a user may hold `Patient` plus at most one staff role, cannot hold both `Catalog Administrator` and `Clinical Reviewer`, `Platform Operator` is excluded from patient/clinical content endpoints, and clinical/catalog approvals enforce `approved_by != created_by`.
- `identity` exposes an `AuthVerifier` port (`ClerkJwtAuthVerifier` in AWS `dev`/deployed envs; `TestHeaderAuthVerifier` allowed only when `AUTH_MODE=test` and `APP_ENV in {"local", "test"}`, failing closed at startup otherwise).
- FastAPI enforces versioned consent (`428 Precondition Required` if missing/stale) on **Doctor Discovery** turns while allowing signed-in **Patients** with stale consent to still view or delete existing history.

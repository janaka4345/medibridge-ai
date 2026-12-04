import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from app.main import create_app
from app.modules.identity.infrastructure.guest_purge import GUEST_PURGE_ADVISORY_LOCK_KEY
from app.modules.identity.infrastructure.orm import ConsentRecordORM, GuestSessionORM
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.infrastructure.security import GUEST_COOKIE_NAME
from app.modules.identity.interface import (
    ActorContext,
    Role,
    clear_user_deactivated_hooks,
    purge_expired_guest_sessions,
    register_user_deactivated_hook,
    require_active_consent,
    require_patient_content_access,
)
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker

RAW_WEBHOOK_SECRET = b"integration_test_svix_secret_32b"
TEST_WEBHOOK_SECRET = "whsec_" + base64.b64encode(RAW_WEBHOOK_SECRET).decode("ascii")


def _make_test_settings(*, active_consent_version: str = "2026-12-01") -> Settings:
    return Settings(
        app_env="test",
        auth_mode="test",
        clerk_webhook_secret=TEST_WEBHOOK_SECRET,
        guest_cookie_signing_key="integration-test-guest-cookie-signing-key",
        active_consent_version=active_consent_version,
    )


def _make_test_app(settings: Settings) -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings

    @app.get("/api/_test/discovery-turn")
    async def _protected_turn(
        actor: Annotated[ActorContext, Depends(require_active_consent)],
    ) -> dict[str, str]:
        if actor.user is not None:
            return {"subject": str(actor.user.id), "kind": "user"}
        assert actor.guest_session is not None
        return {"subject": str(actor.guest_session.id), "kind": "guest"}

    @app.get("/api/_test/patient-history")
    async def _patient_history(
        actor: Annotated[ActorContext, Depends(require_patient_content_access)],
    ) -> dict[str, str]:
        return {"ok": "true", "kind": "user" if actor.user is not None else "guest"}

    return app


def _sign_svix(payload: bytes, svix_id: str = "msg_int_1") -> dict[str, str]:
    ts = str(int(datetime.now(UTC).timestamp()))
    signed_content = f"{svix_id}.{ts}.".encode() + payload
    sig = base64.b64encode(
        hmac.new(RAW_WEBHOOK_SECRET, signed_content, hashlib.sha256).digest()
    ).decode("ascii")
    return {
        "svix-id": svix_id,
        "svix-timestamp": ts,
        "svix-signature": f"v1,{sig}",
        "content-type": "application/json",
    }


@pytest.mark.integration
async def test_jit_provisioning_and_consent_428_gate_for_patient_and_guest() -> None:
    settings = _make_test_settings(active_consent_version="2026-12-01")
    app = _make_test_app(settings)
    clerk_id = f"user_jit_{uuid4().hex[:10]}"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Guest Session bootstrap + 428 gate
        guest_resp = await client.post("/api/guest-sessions")
        assert guest_resp.status_code == 201
        assert GUEST_COOKIE_NAME in guest_resp.cookies

        blocked_guest = await client.get("/api/consent/verify")
        assert blocked_guest.status_code == 428

        consent_guest = await client.post(
            "/api/consent",
            json={"disclaimerAccepted": True, "healthContextAccepted": True},
        )
        assert consent_guest.status_code == 200
        assert consent_guest.json()["isAccepted"] is True

        allowed_guest = await client.get("/api/consent/verify")
        assert allowed_guest.status_code == 200
        assert allowed_guest.json() == {
            "status": "accepted",
            "activeVersion": "2026-12-01",
            "kind": "guest",
        }

        # 2. Signed-in Patient JIT provisioning + 428 gate + version bump
        headers = {"X-Test-Clerk-User-Id": clerk_id}
        me_first = await client.get("/api/me", headers=headers)
        assert me_first.status_code == 200
        first_body = me_first.json()
        assert first_body["kind"] == "user"
        assert first_body["role"] == "patient"
        assert first_body["roles"] == ["patient"]
        assert first_body["consent"]["isAccepted"] is False

        me_second = await client.get("/api/me", headers=headers)
        assert me_second.json()["userId"] == first_body["userId"]

        blocked_patient = await client.get("/api/_test/discovery-turn", headers=headers)
        assert blocked_patient.status_code == 428

        consent_patient = await client.post(
            "/api/consent",
            headers=headers,
            json={"disclaimerAccepted": True, "healthContextAccepted": True},
        )
        assert consent_patient.status_code == 200
        assert consent_patient.json()["isAccepted"] is True

        allowed_patient = await client.get("/api/_test/discovery-turn", headers=headers)
        assert allowed_patient.status_code == 200
        assert allowed_patient.json()["kind"] == "user"

        # Bump active consent version -> 428 on discovery, history still accessible
        bumped_settings = _make_test_settings(active_consent_version="2027-01-01")
        app.dependency_overrides[get_settings] = lambda: bumped_settings

        stale_turn = await client.get("/api/_test/discovery-turn", headers=headers)
        assert stale_turn.status_code == 428

        history_ok = await client.get("/api/_test/patient-history", headers=headers)
        assert history_ok.status_code == 200


@pytest.mark.integration
async def test_svix_webhook_validates_signature_and_deactivates_user() -> None:
    settings = _make_test_settings()
    app = _make_test_app(settings)
    clerk_id = f"user_del_{uuid4().hex[:10]}"

    deactivated_ids: list[UUID] = []

    async def _on_deactivated(user_id: UUID) -> None:
        deactivated_ids.append(user_id)

    register_user_deactivated_hook(_on_deactivated)
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            me = await client.get("/api/me", headers={"X-Test-Clerk-User-Id": clerk_id})
            assert me.status_code == 200
            user_id = UUID(me.json()["userId"])

            payload = json.dumps({"type": "user.deleted", "data": {"id": clerk_id}}).encode("utf-8")

            bad_resp = await client.post(
                "/api/webhooks/clerk",
                content=payload,
                headers={
                    "svix-id": "msg_bad",
                    "svix-timestamp": str(int(datetime.now(UTC).timestamp())),
                    "svix-signature": "v1,invalidSignature==",
                },
            )
            assert bad_resp.status_code == 401

            ok_resp = await client.post(
                "/api/webhooks/clerk",
                content=payload,
                headers=_sign_svix(payload, svix_id="msg_valid_del"),
            )
            assert ok_resp.status_code == 200
            assert ok_resp.json() == {
                "status": "ok",
                "eventType": "user.deleted",
                "deactivated": True,
            }
            assert deactivated_ids == [user_id]

            rejected = await client.get("/api/me", headers={"X-Test-Clerk-User-Id": clerk_id})
            assert rejected.status_code == 403
    finally:
        clear_user_deactivated_hooks()


@pytest.mark.integration
async def test_admin_role_governance_enforces_exclusion_audit_and_content_isolation() -> None:
    settings = _make_test_settings()
    app = _make_test_app(settings)
    operator_clerk_id = f"user_op_{uuid4().hex[:10]}"
    staff_clerk_id = f"user_staff_{uuid4().hex[:10]}"

    # Bootstrap Platform Operator directly in Postgres (as CLI bootstrap does)
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        repo = IdentityRepository(session)
        op_user = await repo.get_or_provision_user(operator_clerk_id)
        await repo.assign_role(
            actor_user_id=None,
            target_user_id=op_user.id,
            new_role=Role.PLATFORM_OPERATOR,
            reason="Integration test bootstrap",
        )
        staff_user = await repo.get_or_provision_user(staff_clerk_id)

    op_headers = {"X-Test-Clerk-User-Id": operator_clerk_id}
    staff_headers = {"X-Test-Clerk-User-Id": staff_clerk_id}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Platform Operator is blocked from patient/clinical content endpoints
        isolated = await client.get("/api/_test/patient-history", headers=op_headers)
        assert isolated.status_code == 403

        # Non-Platform Operator cannot assign roles
        forbidden_grant = await client.post(
            f"/api/admin/users/{staff_user.id}/role",
            headers=staff_headers,
            json={"role": "catalog_administrator", "reason": "Self elevation attempt"},
        )
        assert forbidden_grant.status_code == 403

        # Grant Catalog Administrator
        grant_cat = await client.post(
            f"/api/admin/users/{staff_user.id}/role",
            headers=op_headers,
            json={"role": "catalog_administrator", "reason": "Onboarded catalog admin"},
        )
        assert grant_cat.status_code == 200
        assert grant_cat.json()["role"] == "catalog_administrator"
        assert grant_cat.json()["audit"]["action"] == "grant"

        # Direct switch to Clinical Reviewer violates Catalog Admin ⊥ Clinical Reviewer
        conflict = await client.post(
            f"/api/admin/users/{staff_user.id}/role",
            headers=op_headers,
            json={"role": "clinical_reviewer", "reason": "Conflicting role grant"},
        )
        assert conflict.status_code == 409

        # Revoke first, then grant Clinical Reviewer
        revoke = await client.post(
            f"/api/admin/users/{staff_user.id}/role",
            headers=op_headers,
            json={"role": "patient", "reason": "Revoking catalog admin role"},
        )
        assert revoke.status_code == 200
        assert revoke.json()["audit"]["action"] == "revoke"

        grant_clin = await client.post(
            f"/api/admin/users/{staff_user.id}/role",
            headers=op_headers,
            json={"role": "clinical_reviewer", "reason": "Verified SLMC reviewer"},
        )
        assert grant_clin.status_code == 200
        assert grant_clin.json()["role"] == "clinical_reviewer"

        audit_list = await client.get(
            f"/api/admin/users/{staff_user.id}/role-audit",
            headers=op_headers,
        )
        assert audit_list.status_code == 200
        assert len(audit_list.json()) == 3


@pytest.mark.integration
async def test_advisory_locked_guest_purge_calls_hook_and_cascades_consent() -> None:
    session_factory = get_async_sessionmaker()
    now = datetime.now(UTC)
    expired_id = uuid4()
    active_id = uuid4()

    async with session_factory() as session:
        repo = IdentityRepository(session)
        await repo.create_guest_session(
            session_id=expired_id,
            token_hash=f"expired_{expired_id.hex}",
            expires_at=now - timedelta(hours=1),
        )
        await repo.record_consent(
            user_id=None,
            guest_session_id=expired_id,
            consent_version="2026-12-01",
            disclaimer_accepted=True,
            health_context_accepted=True,
        )
        await repo.create_guest_session(
            session_id=active_id,
            token_hash=f"active_{active_id.hex}",
            expires_at=now + timedelta(hours=12),
        )

    hook_calls: list[list[UUID]] = []

    async def _thread_purge_hook(ids: list[UUID] | tuple[UUID, ...] | object) -> None:
        hook_calls.append(list(ids))  # type: ignore[arg-type]

    # 1. When advisory lock is held on another connection, purge skips cleanly
    engine = get_async_engine()
    async with engine.connect() as lock_conn:
        locked = (
            await lock_conn.execute(
                text("SELECT pg_try_advisory_lock(:k)"),
                {"k": GUEST_PURGE_ADVISORY_LOCK_KEY},
            )
        ).scalar()
        assert locked is True
        try:
            skipped = await purge_expired_guest_sessions(
                session_factory, now=now, hooks=[_thread_purge_hook]
            )
            assert skipped == 0
            assert hook_calls == []
        finally:
            await lock_conn.execute(
                text("SELECT pg_advisory_unlock(:k)"),
                {"k": GUEST_PURGE_ADVISORY_LOCK_KEY},
            )

    # 2. Once unlocked, purge invokes hook, deletes expired session + cascades consent, keeps active
    deleted = await purge_expired_guest_sessions(
        session_factory, now=now, hooks=[_thread_purge_hook]
    )
    assert deleted >= 1
    assert any(expired_id in batch for batch in hook_calls)

    async with session_factory() as session:
        assert await session.get(GuestSessionORM, expired_id) is None
        assert await session.get(GuestSessionORM, active_id) is not None
        consent_left = (
            await session.execute(
                select(ConsentRecordORM).where(ConsentRecordORM.guest_session_id == expired_id)
            )
        ).scalar_one_or_none()
        assert consent_left is None

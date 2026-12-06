"""Integration tests for discovery SSE streaming, intake edits, history, bookmarks, and transfer."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import text

from app.main import create_app
from app.modules.catalog.interface import (
    DOCTOR_NIMALI_ID,
    seed_canonical_specialties_and_aliases,
    seed_e2e_catalog_fixtures,
)
from app.modules.discovery.interface import (
    SSE_DONE_FRAME,
    FakeModelProvider,
    ModelProviderRateLimitError,
    RateLimitConfig,
    RateLimiter,
    RedisSlidingWindowRateLimiter,
    generate_uuid7,
    get_discovery_model_provider,
    get_discovery_rate_limiter,
    open_discovery_checkpointer,
    setup_discovery_checkpointer,
)
from app.modules.identity.interface import (
    GUEST_COOKIE_NAME,
    Role,
    ensure_user_role,
)
from app.modules.safety.interface import seed_dev_clinical_ruleset
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_sessionmaker


def _test_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://app_user:app_password@127.0.0.1:5432/medibridge",
    )


def _test_redis_url() -> str:
    return os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")


def _make_settings(*, active_consent_version: str = "2026-12-01") -> Settings:
    return Settings(
        app_env="test",
        auth_mode="test",
        dev_allow_draft=True,
        database_url=_test_database_url(),
        redis_url=_test_redis_url(),
        guest_cookie_signing_key="integration-test-guest-cookie-signing-key",
        active_consent_version=active_consent_version,
    )


def _make_app(
    settings: Settings,
    *,
    provider: FakeModelProvider | None = None,
    rate_limit_config: RateLimitConfig | None = None,
    rate_limit_prefix: str | None = None,
) -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    if provider is not None:
        app.dependency_overrides[get_discovery_model_provider] = lambda: provider
    if rate_limit_config is not None or rate_limit_prefix is not None:
        prefix = rate_limit_prefix or f"mb:rl:int:{uuid4().hex}"
        cfg = rate_limit_config or RateLimitConfig.from_settings(settings)

        async def _override_limiter() -> AsyncIterator[RateLimiter]:
            redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
            try:
                yield RedisSlidingWindowRateLimiter(redis_client, config=cfg, key_prefix=prefix)
            finally:
                await redis_client.aclose()

        app.dependency_overrides[get_discovery_rate_limiter] = _override_limiter
    return app


def _parse_sse_body(raw_body: str) -> list[dict[str, Any]]:
    raw_frames = [chunk for chunk in raw_body.split("\n\n") if chunk.strip()]
    assert raw_frames[-1] == SSE_DONE_FRAME.strip()
    events: list[dict[str, Any]] = []
    for frame in raw_frames[:-1]:
        assert frame.startswith("data: ")
        events.append(json.loads(frame[len("data: ") :]))
    return events


async def _seed_all(settings: Settings) -> None:
    await setup_discovery_checkpointer(settings.database_url)
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)
        await seed_e2e_catalog_fixtures(session)
        await seed_dev_clinical_ruleset(session, settings=settings)


@pytest.mark.integration
async def test_sse_streaming_428_consent_intake_edit_escalation_and_history() -> None:
    settings = _make_settings()
    await _seed_all(settings)
    app = _make_app(settings, provider=FakeModelProvider())
    clerk_id = f"patient_sse_{uuid4().hex[:10]}"
    headers = {"X-Test-Clerk-User-Id": clerk_id}
    thread_id = str(generate_uuid7())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Consent 428 gate rejects discovery turn before consent is accepted
        blocked = await client.post(
            f"/api/discovery/threads/{thread_id}/messages",
            headers=headers,
            json={"message": "I have an itchy skin rash in Colombo for 3 days"},
        )
        assert blocked.status_code == 428

        # Accept active consent
        consent_resp = await client.post(
            "/api/consent",
            headers=headers,
            json={"disclaimerAccepted": True, "healthContextAccepted": True},
        )
        assert consent_resp.status_code == 200

        # 2. Routine discovery turn streams progressive AI SDK v1 SSE events in strict order
        sse_resp = await client.post(
            f"/api/discovery/threads/{thread_id}/messages",
            headers=headers,
            json={"message": "I have an itchy skin rash in Colombo for 3 days"},
        )
        assert sse_resp.status_code == 200
        assert sse_resp.headers["x-vercel-ai-ui-message-stream"] == "v1"
        assert "text/event-stream" in sse_resp.headers["content-type"]

        events = _parse_sse_body(sse_resp.text)
        types = [e["type"] for e in events]
        assert types[0] == "start"
        assert types[-1] == "finish"
        assert (
            types.index("data-status")
            < types.index("data-safety")
            < types.index("data-intake")
            < types.index("data-specialties")
            < types.index("data-shortlist")
            < types.index("text-start")
            < types.index("text-end")
        )
        shortlist_card = next(e["data"] for e in events if e["type"] == "data-shortlist")
        assert len(shortlist_card["doctors"]) > 0

        # 3a. Partial inline intake edit preserves existing symptoms while updating district
        partial_edit_resp = await client.patch(
            f"/api/discovery/threads/{thread_id}/intake",
            headers=headers,
            json={"district": "Kandy"},
        )
        assert partial_edit_resp.status_code == 200
        partial_events = _parse_sse_body(partial_edit_resp.text)
        partial_intake = next(e["data"] for e in partial_events if e["type"] == "data-intake")
        assert partial_intake["intake"]["district"] == "Kandy"
        assert "skin_rash" in partial_intake["intake"]["symptoms"]

        # 3b. Inline Structured Intake edit re-enters at pass2_safety_gate and escalates on red flag
        edit_resp = await client.patch(
            f"/api/discovery/threads/{thread_id}/intake",
            headers=headers,
            json={
                "ageBand": "adult_18_to_64",
                "severity": "severe",
                "onset": "sudden",
                "symptoms": ["chest_pain", "shortness_of_breath"],
                "district": "Colombo",
            },
        )
        assert edit_resp.status_code == 200
        edit_events = _parse_sse_body(edit_resp.text)
        edit_types = [e["type"] for e in edit_events]
        assert "data-safety" in edit_types
        assert "data-intake" in edit_types
        assert "data-shortlist" not in edit_types
        edit_safety = next(e["data"] for e in edit_events if e["type"] == "data-safety")
        assert edit_safety["outcome"] == "emergency"
        assert edit_safety["hotline"] == "1990"

        # 4. Signed-in Patient history lists thread and reloads all persisted discovery_turns
        list_resp = await client.get("/api/discovery/threads", headers=headers)
        assert list_resp.status_code == 200
        listed = list_resp.json()["items"]
        assert len(listed) == 1
        assert listed[0]["id"] == thread_id
        assert listed[0]["turnCount"] == 3
        assert listed[0]["lastSafetyOutcome"] == "emergency"

        detail_resp = await client.get(f"/api/discovery/threads/{thread_id}", headers=headers)
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert len(detail["turns"]) == 3
        assert detail["turns"][0]["entryMode"] == "message"
        assert detail["turns"][0]["shortlist"] is not None
        assert detail["turns"][1]["entryMode"] == "intake_edit"
        assert detail["turns"][1]["intake"]["intake"]["district"] == "Kandy"
        assert "skin_rash" in detail["turns"][1]["intake"]["intake"]["symptoms"]
        assert detail["turns"][2]["entryMode"] == "intake_edit"
        assert detail["turns"][2]["safety"]["outcome"] == "emergency"
        assert detail["turns"][2]["shortlist"] is None

        # 5. Saved Doctors CRUD for signed-in Patient
        save_resp = await client.post(
            "/api/discovery/saved-doctors",
            headers=headers,
            json={"doctorId": str(DOCTOR_NIMALI_ID), "note": "Colombo dermatology"},
        )
        assert save_resp.status_code == 201
        assert save_resp.json()["doctor"]["doctorId"] == str(DOCTOR_NIMALI_ID)

        saved_list = await client.get("/api/discovery/saved-doctors", headers=headers)
        assert saved_list.status_code == 200
        assert len(saved_list.json()["items"]) == 1

        del_saved = await client.delete(
            f"/api/discovery/saved-doctors/{DOCTOR_NIMALI_ID}",
            headers=headers,
        )
        assert del_saved.status_code == 204

        # 6. Soft-delete thread removes it from history and scrubs LangGraph checkpoint
        del_thread = await client.delete(f"/api/discovery/threads/{thread_id}", headers=headers)
        assert del_thread.status_code == 204
        after_delete = await client.get(f"/api/discovery/threads/{thread_id}", headers=headers)
        assert after_delete.status_code == 404

    async with open_discovery_checkpointer(settings.database_url, run_setup=False) as cp:
        assert await cp.aget_tuple({"configurable": {"thread_id": thread_id}}) is None


@pytest.mark.integration
async def test_degraded_fallback_and_rate_limit_enforcement() -> None:
    settings = _make_settings()
    await _seed_all(settings)
    prefix = f"mb:rl:int:{uuid4().hex}"
    app = _make_app(
        settings,
        provider=FakeModelProvider(raise_on_synthesis=ModelProviderRateLimitError("429")),
        rate_limit_config=RateLimitConfig(patient_turns_per_hour=1, patient_turns_per_24h=5),
        rate_limit_prefix=prefix,
    )
    clerk_id = f"patient_deg_{uuid4().hex[:10]}"
    headers = {"X-Test-Clerk-User-Id": clerk_id}
    thread_id = str(generate_uuid7())

    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            await client.post(
                "/api/consent",
                headers=headers,
                json={"disclaimerAccepted": True, "healthContextAccepted": True},
            )

            # 1. Upstream provider rate limit degrades cleanly via data-degraded SSE card
            resp = await client.post(
                f"/api/discovery/threads/{thread_id}/messages",
                headers=headers,
                json={"message": "I have an itchy skin rash in Colombo for 3 days"},
            )
            assert resp.status_code == 200
            events = _parse_sse_body(resp.text)
            degraded_events = [e for e in events if e["type"] == "data-degraded"]
            assert len(degraded_events) == 1
            assert degraded_events[0]["data"]["reason"] == "rate_limited"
            assert degraded_events[0]["data"]["manual_search_available"] is True
            assert degraded_events[0]["data"]["suggested_district"] == "Colombo"

            # 2. Second turn within 1-turn/hr Redis budget returns 429 with Retry-After
            rate_limited = await client.post(
                f"/api/discovery/threads/{thread_id}/messages",
                headers=headers,
                json={"message": "Another follow-up question"},
            )
            assert rate_limited.status_code == 429
            assert int(rate_limited.headers["retry-after"]) >= 1
    finally:
        redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
        keys = [k async for k in redis_client.scan_iter(f"{prefix}:*")]
        if keys:
            await redis_client.delete(*keys)
        await redis_client.aclose()


@pytest.mark.integration
async def test_guest_boundary_and_atomic_guest_to_patient_transfer() -> None:
    settings = _make_settings()
    await _seed_all(settings)
    app = _make_app(settings, provider=FakeModelProvider())
    guest_thread_id = str(generate_uuid7())
    patient_clerk_id = f"patient_xfer_{uuid4().hex[:10]}"
    operator_clerk_id = f"operator_blk_{uuid4().hex[:10]}"

    # Provision a Platform Operator to verify content isolation (403)
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        await ensure_user_role(
            session,
            clerk_user_id=operator_clerk_id,
            role=Role.PLATFORM_OPERATOR,
            reason="integration test isolation check",
        )

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Guest Session bootstrap + consent
        guest_resp = await client.post("/api/guest-sessions")
        assert guest_resp.status_code == 201
        guest_session_id = guest_resp.json()["guestSessionId"]
        raw_guest_cookie = guest_resp.cookies[GUEST_COOKIE_NAME]

        # Guest cannot access history, saved-doctors, or guest-transfer (401)
        assert (await client.get("/api/discovery/threads")).status_code == 401
        assert (await client.get(f"/api/discovery/threads/{guest_thread_id}")).status_code == 401
        assert (await client.delete(f"/api/discovery/threads/{guest_thread_id}")).status_code == 401
        assert (await client.get("/api/discovery/saved-doctors")).status_code == 401
        assert (
            await client.post(
                "/api/discovery/saved-doctors",
                json={"doctorId": str(DOCTOR_NIMALI_ID)},
            )
        ).status_code == 401
        assert (
            await client.delete(f"/api/discovery/saved-doctors/{DOCTOR_NIMALI_ID}")
        ).status_code == 401
        assert (await client.post("/api/discovery/guest-transfer")).status_code == 401

        # Platform Operator is blocked from patient content endpoints (403)
        op_headers = {"X-Test-Clerk-User-Id": operator_clerk_id}
        assert (await client.get("/api/discovery/threads", headers=op_headers)).status_code == 403
        assert (
            await client.get("/api/discovery/saved-doctors", headers=op_headers)
        ).status_code == 403

        # Guest accepts consent and completes a discovery turn
        assert (
            await client.post(
                "/api/consent",
                json={"disclaimerAccepted": True, "healthContextAccepted": True},
            )
        ).status_code == 200

        guest_turn = await client.post(
            f"/api/discovery/threads/{guest_thread_id}/messages",
            json={"message": "I have an itchy skin rash in Colombo for 3 days"},
        )
        assert guest_turn.status_code == 200
        assert any(e["type"] == "data-shortlist" for e in _parse_sse_body(guest_turn.text))

        # 2. User signs in and opts in to atomic guest-to-patient transfer
        patient_headers = {"X-Test-Clerk-User-Id": patient_clerk_id}
        transfer_resp = await client.post("/api/discovery/guest-transfer", headers=patient_headers)
        assert transfer_resp.status_code == 200
        transfer_body = transfer_resp.json()
        assert transfer_body["guestSessionId"] == guest_session_id
        assert transfer_body["transferredThreadCount"] == 1
        assert transfer_body["transferredThreadIds"] == [guest_thread_id]

        # 3. Signed-in Patient immediately owns the thread + turns + LangGraph checkpoint
        # (even before accepting patient-level consent, per ADR-0002 history access rule)
        detail = await client.get(
            f"/api/discovery/threads/{guest_thread_id}",
            headers=patient_headers,
        )
        assert detail.status_code == 200
        assert len(detail.json()["turns"]) == 1
        assert detail.json()["turns"][0]["shortlist"] is not None

        # 4. Replaying transfer with the same cookie is rejected with 409 Conflict
        replay = await client.post(
            "/api/discovery/guest-transfer",
            headers=patient_headers,
            cookies={GUEST_COOKIE_NAME: raw_guest_cookie},
        )
        assert replay.status_code == 409

        # 5. Expired guest session cannot be transferred (410 Gone)
        expired_guest = await client.post("/api/guest-sessions")
        expired_id = UUID(expired_guest.json()["guestSessionId"])
        async with session_factory() as session:
            await session.execute(
                text("UPDATE guest_sessions SET expires_at = :exp WHERE id = :id"),
                {"exp": datetime.now(UTC) - timedelta(minutes=5), "id": expired_id},
            )
            await session.commit()

        expired_transfer = await client.post(
            "/api/discovery/guest-transfer",
            headers=patient_headers,
        )
        assert expired_transfer.status_code == 410

    # Verify transferred thread has expires_at cleared and checkpoint intact
    async with session_factory() as verify_session:
        row = (
            await verify_session.execute(
                text(
                    "SELECT user_id, guest_session_id, expires_at "
                    "FROM discovery_threads WHERE id = :tid"
                ),
                {"tid": UUID(guest_thread_id)},
            )
        ).one()
        assert row[0] is not None
        assert row[1] is None
        assert row[2] is None

    async with open_discovery_checkpointer(settings.database_url, run_setup=False) as cp:
        assert await cp.aget_tuple({"configurable": {"thread_id": guest_thread_id}}) is not None
        await cp.adelete_thread(guest_thread_id)

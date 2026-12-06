"""Integration tests for AsyncPostgresSaver checkpointing, guest purge, and Redis rate limiting."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from redis.asyncio import Redis
from sqlalchemy import text

from app.modules.catalog.interface import (
    seed_canonical_specialties_and_aliases,
    seed_e2e_catalog_fixtures,
)
from app.modules.discovery.interface import (
    CatalogInterfaceGateway,
    DiscoveryThreadRepository,
    FakeModelProvider,
    RateLimitConfig,
    RedisSlidingWindowRateLimiter,
    SafetyInterfaceGateway,
    build_discovery_graph,
    build_guest_discovery_purge_hook,
    generate_uuid7,
    open_discovery_checkpointer,
    run_graph_turn,
    setup_discovery_checkpointer,
)
from app.modules.identity.interface import purge_expired_guest_sessions
from app.modules.safety.interface import (
    get_active_clinical_ruleset,
    seed_dev_clinical_ruleset,
)
from app.shared.config import Settings
from app.shared.db.session import get_async_sessionmaker


def _test_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://app_user:app_password@127.0.0.1:5432/medibridge",
    )


def _test_redis_url() -> str:
    return os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")


@pytest.mark.integration
async def test_async_postgres_saver_multiturn_and_post_emergency_reevaluation() -> None:
    db_url = _test_database_url()
    session_factory = get_async_sessionmaker()
    settings = Settings(app_env="test", dev_allow_draft=True, database_url=db_url)

    # Run AsyncPostgresSaver.setup() BEFORE opening any SQLAlchemy session transaction
    # so CREATE INDEX CONCURRENTLY never blocks on an open virtualxid.
    await setup_discovery_checkpointer(db_url)

    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)
        await seed_e2e_catalog_fixtures(session)
        await seed_dev_clinical_ruleset(session, settings=settings)
        ruleset = await get_active_clinical_ruleset(session, settings=settings)
        assert ruleset is not None

        safety_gw = SafetyInterfaceGateway(ruleset=ruleset, allow_draft=True)
        catalog_gw = CatalogInterfaceGateway(session)
        provider = FakeModelProvider()

        async with open_discovery_checkpointer(db_url, run_setup=False) as checkpointer:
            graph = build_discovery_graph(
                safety_gateway=safety_gw,
                catalog_gateway=catalog_gw,
                model_provider=provider,
                checkpointer=checkpointer,
            )

            # 1. Multi-turn checkpointing: Turn 1 asks for clarification, Turn 2 provides symptom
            thread_id = str(generate_uuid7())
            turn1 = await run_graph_turn(
                graph,
                thread_id=thread_id,
                user_message="I don't feel well today",
            )
            assert turn1.awaiting_clarification is True
            assert turn1.clarification_turns_used == 1

            turn2 = await run_graph_turn(
                graph,
                thread_id=thread_id,
                user_message="I have an itchy skin rash in Colombo for 3 days",
            )
            assert turn2.safety.outcome == "routine"
            assert turn2.shortlist is not None
            assert len(turn2.shortlist.doctors) > 0
            assert turn2.clarification_turns_used == 1

            # 2. Post-emergency clarification re-evaluation on the same checkpointed thread:
            # Turn 3 triggers Pass 1 emergency; Turn 4 clarifies with negated chest pain
            turn3 = await run_graph_turn(
                graph,
                thread_id=thread_id,
                user_message="Actually I have severe crushing chest pain right now",
            )
            assert turn3.safety.outcome == "emergency"
            assert turn3.trajectory_nodes == ("pass1_safety_gate", "emergency_response")

            turn4 = await run_graph_turn(
                graph,
                thread_id=thread_id,
                user_message=(
                    "Sorry I mistyped, no chest pain at all, only an itchy skin rash in Colombo"
                ),
            )
            assert turn4.safety.outcome == "routine"
            assert turn4.shortlist is not None
            assert len(turn4.shortlist.doctors) > 0

            # Clean up test checkpoint
            await checkpointer.adelete_thread(thread_id)


@pytest.mark.integration
async def test_guest_purge_hook_deletes_discovery_threads_and_checkpoints() -> None:
    db_url = _test_database_url()
    session_factory = get_async_sessionmaker()
    settings = Settings(app_env="test", dev_allow_draft=True, database_url=db_url)

    expired_guest_id = uuid4()
    guest_thread_id = generate_uuid7()
    expired_at = datetime.now(UTC) - timedelta(hours=2)

    await setup_discovery_checkpointer(db_url)

    async with session_factory() as session:
        await seed_canonical_specialties_and_aliases(session)
        await seed_dev_clinical_ruleset(session, settings=settings)
        ruleset = await get_active_clinical_ruleset(session, settings=settings)
        assert ruleset is not None

        # Insert an expired guest session row
        await session.execute(
            text(
                "INSERT INTO guest_sessions (id, token_hash, expires_at) "
                "VALUES (:id, :token_hash, :expires_at)"
            ),
            {
                "id": expired_guest_id,
                "token_hash": f"test-expired-hash-{expired_guest_id.hex}",
                "expires_at": expired_at,
            },
        )
        await session.commit()

        # Create a discovery_thread owned by that guest session
        repo = DiscoveryThreadRepository(session)
        await repo.create_thread(
            thread_id=guest_thread_id,
            guest_session_id=expired_guest_id,
            expires_at=expired_at,
            title="Expired guest consultation",
        )

        # Write a LangGraph Postgres checkpoint for guest_thread_id
        async with open_discovery_checkpointer(db_url, run_setup=False) as checkpointer:
            graph = build_discovery_graph(
                safety_gateway=SafetyInterfaceGateway(ruleset=ruleset, allow_draft=True),
                catalog_gateway=CatalogInterfaceGateway(session),
                model_provider=FakeModelProvider(),
                checkpointer=checkpointer,
            )
            await run_graph_turn(
                graph,
                thread_id=str(guest_thread_id),
                user_message="I don't feel well",
            )
            saved_before = await checkpointer.aget_tuple(
                {"configurable": {"thread_id": str(guest_thread_id)}}
            )
            assert saved_before is not None

    # Execute identity's guest purge with discovery's adelete_thread hook
    hook = build_guest_discovery_purge_hook(session_factory, database_url=db_url)
    purged_count = await purge_expired_guest_sessions(
        session_factory,
        hooks=[hook],
    )
    assert purged_count >= 1

    # Confirm both discovery_threads and AsyncPostgresSaver checkpoints are purged
    async with session_factory() as verify_session:
        thread_row = await verify_session.execute(
            text("SELECT id FROM discovery_threads WHERE id = :tid"),
            {"tid": guest_thread_id},
        )
        assert thread_row.scalar() is None

    async with open_discovery_checkpointer(db_url, run_setup=False) as verify_cp:
        saved_after = await verify_cp.aget_tuple(
            {"configurable": {"thread_id": str(guest_thread_id)}}
        )
        assert saved_after is None


@pytest.mark.integration
async def test_redis_sliding_window_rate_limiter_guest_vs_patient_budgets() -> None:
    redis_client = Redis.from_url(_test_redis_url(), decode_responses=True)
    prefix = f"mb:rl:test:{uuid4().hex}"
    limiter = RedisSlidingWindowRateLimiter(
        redis_client,
        config=RateLimitConfig(
            guest_turns_per_hour=2,
            guest_turns_per_24h=3,
            guest_ip_requests_per_hour=4,
            patient_turns_per_hour=4,
            patient_turns_per_24h=5,
        ),
        key_prefix=prefix,
    )
    try:
        base_ms = 1_700_000_000_000

        # Guest hits 1h limit on 3rd request
        r1 = await limiter.check_and_consume(
            user_mode="guest", subject_id="guest-a", client_ip="10.0.0.1", now_ms=base_ms
        )
        r2 = await limiter.check_and_consume(
            user_mode="guest", subject_id="guest-a", client_ip="10.0.0.1", now_ms=base_ms + 1000
        )
        r3 = await limiter.check_and_consume(
            user_mode="guest", subject_id="guest-a", client_ip="10.0.0.1", now_ms=base_ms + 2000
        )
        assert r1.allowed is True
        assert r2.allowed is True
        assert r3.allowed is False
        assert r3.limit_name == "guest_turns_per_hour"
        assert r3.retry_after_seconds >= 1

        # 61 minutes later, 1h window clears; 3rd total turn allowed, 4th hits 24h limit
        later_ms = base_ms + 3_660_000
        r4 = await limiter.check_and_consume(
            user_mode="guest", subject_id="guest-a", client_ip="10.0.0.1", now_ms=later_ms
        )
        r5 = await limiter.check_and_consume(
            user_mode="guest", subject_id="guest-a", client_ip="10.0.0.1", now_ms=later_ms + 1000
        )
        assert r4.allowed is True
        assert r5.allowed is False
        assert r5.limit_name == "guest_turns_per_24h"

        # Signed-in Patient has independent higher budget (4/hr)
        for idx in range(4):
            res = await limiter.check_and_consume(
                user_mode="patient",
                subject_id="patient-a",
                now_ms=base_ms + idx * 1000,
            )
            assert res.allowed is True
        p5 = await limiter.check_and_consume(
            user_mode="patient",
            subject_id="patient-a",
            now_ms=base_ms + 5000,
        )
        assert p5.allowed is False
        assert p5.limit_name == "patient_turns_per_hour"
    finally:
        keys = [k async for k in redis_client.scan_iter(f"{prefix}:*")]
        if keys:
            await redis_client.delete(*keys)
        await redis_client.aclose()

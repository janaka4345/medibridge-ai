"""Unified AsyncPostgresSaver checkpointer and Guest Session discovery thread purge callback."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import UUID

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.errors import UndefinedTable
from sqlalchemy import CursorResult, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.discovery.domain.xml_isolation import generate_uuid7
from app.modules.discovery.infrastructure.orm import DiscoveryThreadORM

logger = logging.getLogger(__name__)


def psycopg_conn_string(database_url: str) -> str:
    """Convert SQLAlchemy psycopg URL into a libpq PostgreSQL URI for AsyncPostgresSaver."""
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    return database_url


async def setup_discovery_checkpointer(database_url: str) -> None:
    """Idempotently initialize AsyncPostgresSaver tables/indexes.

    IMPORTANT: Must be called outside any open Postgres transaction because
    `AsyncPostgresSaver.setup()` runs `CREATE INDEX CONCURRENTLY`, which blocks on
    older open virtualxids.
    """
    conn_str = psycopg_conn_string(database_url)
    async with AsyncPostgresSaver.from_conn_string(conn_str) as checkpointer:
        await checkpointer.setup()


@asynccontextmanager
async def open_discovery_checkpointer(
    database_url: str,
    *,
    run_setup: bool = False,
) -> AsyncIterator[AsyncPostgresSaver]:
    """Open an AsyncPostgresSaver checkpointer backed by the primary Postgres database."""
    conn_str = psycopg_conn_string(database_url)
    async with AsyncPostgresSaver.from_conn_string(conn_str) as checkpointer:
        if run_setup:
            await checkpointer.setup()
        yield checkpointer


class DiscoveryThreadRepository:
    """Persistence repository for discovery_threads ownership and guest purge lookups."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_thread(
        self,
        *,
        thread_id: UUID | None = None,
        user_id: UUID | None = None,
        guest_session_id: UUID | None = None,
        expires_at: datetime | None = None,
        title: str | None = None,
    ) -> DiscoveryThreadORM:
        if (user_id is None) == (guest_session_id is None):
            raise ValueError("Exactly one of user_id or guest_session_id must be provided")
        row = DiscoveryThreadORM(
            id=thread_id or generate_uuid7(),
            user_id=user_id,
            guest_session_id=guest_session_id,
            expires_at=expires_at,
            title=title,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return row

    async def find_thread_ids_by_guest_session_ids(
        self,
        guest_session_ids: Sequence[UUID],
    ) -> list[UUID]:
        if not guest_session_ids:
            return []
        stmt = select(DiscoveryThreadORM.id).where(
            DiscoveryThreadORM.guest_session_id.in_(list(guest_session_ids))
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def delete_threads_by_ids(self, thread_ids: Sequence[UUID]) -> int:
        if not thread_ids:
            return 0
        stmt = delete(DiscoveryThreadORM).where(DiscoveryThreadORM.id.in_(list(thread_ids)))
        result = await self._session.execute(stmt)
        await self._session.commit()
        if isinstance(result, CursorResult):
            return int(result.rowcount or 0)
        return 0


async def purge_guest_discovery_threads(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    database_url: str,
    expired_guest_session_ids: Sequence[UUID],
) -> int:
    """Purge discovery_threads and LangGraph Postgres checkpoints for expired guest sessions."""
    if not expired_guest_session_ids:
        return 0

    async with session_factory() as session:
        repo = DiscoveryThreadRepository(session)
        thread_ids = await repo.find_thread_ids_by_guest_session_ids(expired_guest_session_ids)
    if not thread_ids:
        return 0

    try:
        async with open_discovery_checkpointer(database_url, run_setup=False) as checkpointer:
            for tid in thread_ids:
                await checkpointer.adelete_thread(str(tid))
    except UndefinedTable:
        logger.debug("LangGraph checkpoint tables not initialized yet; skipping adelete_thread.")

    async with session_factory() as delete_session:
        deleted = await DiscoveryThreadRepository(delete_session).delete_threads_by_ids(thread_ids)
        logger.info("Purged %d expired guest discovery threads and checkpoints.", deleted)
        return deleted


def build_guest_discovery_purge_hook(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    database_url: str,
) -> Callable[[Sequence[UUID]], Awaitable[None]]:
    """Build a callback compatible with `identity.interface.register_guest_purge_hook`."""

    async def _hook(expired_guest_session_ids: Sequence[UUID]) -> None:
        await purge_guest_discovery_threads(
            session_factory,
            database_url=database_url,
            expired_guest_session_ids=expired_guest_session_ids,
        )

    return _hook

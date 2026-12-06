import asyncio
import logging
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.identity.application.ports import GuestThreadPurgeHook
from app.modules.identity.infrastructure.repository import IdentityRepository

logger = logging.getLogger(__name__)

GUEST_PURGE_ADVISORY_LOCK_KEY = 420003

_guest_purge_hooks: list[GuestThreadPurgeHook] = []


def register_guest_purge_hook(hook: GuestThreadPurgeHook) -> None:
    if hook not in _guest_purge_hooks:
        _guest_purge_hooks.append(hook)


def clear_guest_purge_hooks() -> None:
    _guest_purge_hooks.clear()


async def purge_expired_guest_sessions(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    now: datetime | None = None,
    hooks: Sequence[GuestThreadPurgeHook] | None = None,
) -> int:
    """Purge 24h-expired Guest Sessions under a Postgres advisory lock."""
    active_hooks = list(_guest_purge_hooks) if hooks is None else list(hooks)

    async with session_factory() as lock_session:
        lock_result = await lock_session.execute(
            text("SELECT pg_try_advisory_lock(:lock_key)"),
            {"lock_key": GUEST_PURGE_ADVISORY_LOCK_KEY},
        )
        acquired = bool(lock_result.scalar())
        if not acquired:
            logger.debug("Skipping expired guest purge; advisory lock is held by another worker.")
            return 0

        try:
            async with session_factory() as session:
                try:
                    repo = IdentityRepository(session)
                    expired_ids = await repo.find_expired_guest_session_ids(
                        now=now or datetime.now(UTC)
                    )
                    if not expired_ids:
                        return 0

                    for hook in active_hooks:
                        await hook(expired_ids)

                    deleted_count = await repo.delete_guest_sessions(expired_ids)
                    logger.info("Purged %d expired guest sessions.", deleted_count)
                    return deleted_count
                except Exception:
                    await session.rollback()
                    raise
        finally:
            await lock_session.execute(
                text("SELECT pg_advisory_unlock(:lock_key)"),
                {"lock_key": GUEST_PURGE_ADVISORY_LOCK_KEY},
            )


async def run_guest_purge_loop(
    session_factory: async_sessionmaker[AsyncSession],
    interval_seconds: int,
) -> None:
    """Hourly background purge loop executed within the FastAPI lifespan."""
    interval = max(1, interval_seconds)
    while True:
        try:
            await asyncio.sleep(interval)
            await purge_expired_guest_sessions(session_factory)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Expired guest session purge iteration failed.")

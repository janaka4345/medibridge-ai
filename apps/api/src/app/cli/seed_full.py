"""Idempotent full database seeder for local testing and dev RDS environments."""

import asyncio
import sys
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import seed_full_catalog_fixtures
from app.modules.ingestion.interface import seed_v1_data_sources
from app.modules.safety.interface import seed_dev_clinical_ruleset
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

ALLOWED_FULL_SEED_ENVS = frozenset({"local", "test", "dev"})

__all__ = [
    "ALLOWED_FULL_SEED_ENVS",
    "assert_full_seed_allowed",
    "main",
    "seed_full_database",
]


def assert_full_seed_allowed(settings: Settings) -> None:
    """Fail closed if APP_ENV is not 'local', 'test', or 'dev'."""
    if settings.app_env not in ALLOWED_FULL_SEED_ENVS:
        raise RuntimeError(
            f"Refusing to run seed_full when APP_ENV={settings.app_env!r}. "
            "seed_full is strictly restricted to APP_ENV in {'local', 'test', 'dev'}."
        )


async def seed_full_database(
    session: AsyncSession,
    *,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Idempotently seed full catalog fixtures, dev clinical ruleset, and v1 data sources."""
    effective_settings = settings or get_settings()
    assert_full_seed_allowed(effective_settings)

    summary = await seed_full_catalog_fixtures(session, now=now)
    _, ruleset_changed = await seed_dev_clinical_ruleset(session, settings=effective_settings)
    summary["clinical_rulesets_changed"] = int(ruleset_changed)
    sources_created = await seed_v1_data_sources(session, approve_fixture_sources=True)
    summary["ingestion_data_sources_created"] = sources_created
    return summary


async def _main_async() -> None:
    settings = get_settings()
    assert_full_seed_allowed(settings)
    session_factory = get_async_sessionmaker()
    try:
        async with session_factory() as session:
            summary = await seed_full_database(session, settings=settings)
            print(f"Seeded full database: {summary}")
    finally:
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()

"""Idempotent CLI to seed ruleset_v0_1_0_dev.json without overwriting active approved rulesets."""

import asyncio
import sys

from app.modules.safety.interface import seed_dev_clinical_ruleset
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


async def run_seed_clinical_ruleset(settings: Settings | None = None) -> tuple[str, bool, bool]:
    effective_settings = settings or get_settings()
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        record, changed = await seed_dev_clinical_ruleset(session, settings=effective_settings)
        return record.version, record.is_active, changed


async def _main_async() -> None:
    try:
        version, is_active, changed = await run_seed_clinical_ruleset()
        print(
            f"Seeded clinical ruleset: version={version}, is_active={is_active}, changed={changed}"
        )
    finally:
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()

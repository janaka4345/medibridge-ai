"""Idempotent CLI to seed the 19 canonical specialties and starter aliases."""

import asyncio
import sys

from app.modules.catalog.interface import seed_canonical_specialties_and_aliases
from app.shared.db.session import get_async_engine, get_async_sessionmaker

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


async def run_seed_catalog_specialties() -> tuple[int, int]:
    session_factory = get_async_sessionmaker()
    async with session_factory() as session:
        return await seed_canonical_specialties_and_aliases(session)


async def _main_async() -> None:
    try:
        specs_created, aliases_created = await run_seed_catalog_specialties()
        print(
            f"Seeded canonical specialties: created={specs_created}, "
            f"aliases_created={aliases_created}"
        )
    finally:
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()

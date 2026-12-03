import asyncio
import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture(scope="session", autouse=True)
def run_migrations_for_integration(request: pytest.FixtureRequest) -> Generator[None, None, None]:
    has_integration = any(
        item.get_closest_marker("integration") is not None for item in request.session.items
    )
    if has_integration:
        api_root = Path(__file__).resolve().parents[1]
        alembic_cfg = Config(str(api_root / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(api_root / "alembic"))
        command.upgrade(alembic_cfg, "head")
    yield

import os
import uuid
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

# Set minimal env before app imports
os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://test:test@localhost:5432/test"
)

from app.features.chat.agent.runtime import AgentRuntime, set_agent_runtime
from app.features.chat.tests.fake_agent import FakeAgent
from app.main import create_app
from app.shared.auth.dependencies import AuthenticatedUser, get_current_user
from app.shared.db.dependencies import get_async_db


DEV_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def fake_agent() -> FakeAgent:
    return FakeAgent()


@pytest.fixture
def app(fake_agent: FakeAgent):
    runtime = AgentRuntime()
    runtime._agent = fake_agent  # noqa: SLF001
    set_agent_runtime(runtime)

    application = create_app()

    async def override_user() -> AuthenticatedUser:
        return AuthenticatedUser(id=DEV_USER_ID, display_name="Dev User")

    async def override_db() -> AsyncGenerator[AsyncSession, None]:
        session = AsyncMock(spec=AsyncSession)
        yield session

    application.dependency_overrides[get_current_user] = override_user
    application.dependency_overrides[get_async_db] = override_db
    return application


@pytest.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db.session import get_async_db as _get_async_db


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in _get_async_db():
        yield session

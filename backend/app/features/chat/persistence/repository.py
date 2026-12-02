from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.persistence.models import Message, Thread
from app.shared.exceptions import NotFoundError


class ConversationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_threads(self, user_id: UUID) -> list[Thread]:
        result = await self._db.scalars(
            select(Thread)
            .where(Thread.user_id == user_id)
            .order_by(Thread.updated_at.desc())
        )
        return list(result.all())

    async def create_thread(self, user_id: UUID, title: str = "New Chat") -> Thread:
        thread = Thread(user_id=user_id, title=title)
        self._db.add(thread)
        await self._db.commit()
        await self._db.refresh(thread)
        return thread

    async def get_thread_for_user(self, user_id: UUID, thread_id: UUID) -> Thread:
        thread = await self._db.scalar(
            select(Thread).where(Thread.id == thread_id, Thread.user_id == user_id)
        )
        if thread is None:
            raise NotFoundError("Thread not found")
        return thread

    async def list_messages(self, thread_id: UUID) -> list[Message]:
        result = await self._db.scalars(
            select(Message)
            .where(Message.thread_id == thread_id)
            .order_by(Message.created_at.asc())
        )
        return list(result.all())

    async def add_message(self, thread_id: UUID, role: str, content: str) -> Message:
        message = Message(thread_id=thread_id, role=role, content=content)
        self._db.add(message)
        await self._db.commit()
        await self._db.refresh(message)
        return message

    async def touch_thread(self, thread: Thread, title: str | None = None) -> Thread:
        if title and (not thread.title or thread.title == "New Chat"):
            thread.title = title[:255]
        thread.updated_at = datetime.now(UTC)
        self._db.add(thread)
        await self._db.commit()
        await self._db.refresh(thread)
        return thread

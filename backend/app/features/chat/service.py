import logging
from collections.abc import AsyncIterator
from uuid import UUID

from app.features.chat.agent.runtime import get_agent_runtime
from app.features.chat.persistence.repository import ConversationRepository
from app.features.chat.schemas import UIMessage
from app.features.chat.streaming.agent_events import (
    AgentStreamEvent,
    AgentStreamParser,
    TextDeltaEvent,
)
from app.features.chat.streaming.event_mapper import (
    extract_text_from_chunk,
    to_langchain_messages,
)
from app.features.chat.streaming.message_parsing import extract_latest_user_text
from app.features.chat.streaming.ui_message_stream import (
    stream_agent_response_async_complete,
)
from app.shared.db.session import AsyncSessionLocal
from app.shared.exceptions import AppError

logger = logging.getLogger(__name__)


async def list_threads(user_id: UUID) -> list:
    async with AsyncSessionLocal() as db:
        repo = ConversationRepository(db)
        threads = await repo.list_threads(user_id)
        return threads


async def create_thread(user_id: UUID):
    async with AsyncSessionLocal() as db:
        repo = ConversationRepository(db)
        return await repo.create_thread(user_id)


async def list_messages(user_id: UUID, thread_id: UUID) -> list:
    async with AsyncSessionLocal() as db:
        repo = ConversationRepository(db)
        await repo.get_thread_for_user(user_id, thread_id)
        return await repo.list_messages(thread_id)


async def stream_chat(
    user_id: UUID,
    thread_id: UUID,
    request_messages: list[UIMessage],
) -> AsyncIterator[str]:
    user_text = extract_latest_user_text(request_messages)

    if not user_text:
        raise AppError("No user message provided")

    async def generate() -> AsyncIterator[str]:
        async with AsyncSessionLocal() as db:
            repo = ConversationRepository(db)
            thread = await repo.get_thread_for_user(user_id, thread_id)

            await repo.add_message(thread.id, role="user", content=user_text)
            db_messages = await repo.list_messages(thread.id)
            langchain_messages = to_langchain_messages(db_messages)

            agent = get_agent_runtime().agent
            config = {"configurable": {"thread_id": str(thread_id)}}

            async def agent_events() -> AsyncIterator[AgentStreamEvent]:
                parser = AgentStreamParser()
                saw_content = False

                async for _mode, chunk in agent.astream(
                    {"messages": langchain_messages},
                    config=config,
                    stream_mode=["messages"],
                ):
                    message_chunk = chunk[0] if isinstance(chunk, tuple) else chunk
                    for event in parser.parse(message_chunk):
                        saw_content = True
                        yield event

                if saw_content:
                    return

                result = await agent.ainvoke(
                    {"messages": langchain_messages}, config=config
                )
                if not isinstance(result, dict) or not result.get("messages"):
                    return

                fallback_parser = AgentStreamParser()
                for message in result["messages"]:
                    for event in fallback_parser.parse(message):
                        yield event

                if not fallback_parser.has_text:
                    final_text = extract_text_from_chunk(result["messages"][-1])
                    if final_text:
                        yield TextDeltaEvent(delta=final_text)

            async def on_complete(full_text: str) -> None:
                await repo.add_message(thread.id, role="assistant", content=full_text)
                title = (
                    user_text.strip()[:80]
                    if not thread.title or thread.title == "New Chat"
                    else None
                )
                await repo.touch_thread(thread, title=title)

            async for event in stream_agent_response_async_complete(
                agent_events(), on_complete=on_complete
            ):
                yield event

    async for event in generate():
        yield event

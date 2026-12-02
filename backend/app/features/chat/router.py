from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat import service
from app.features.chat.schemas import (
    ChatRequest,
    MessageResponse,
    ThreadCreateResponse,
    ThreadResponse,
)
from app.features.chat.streaming.ui_message_stream import STREAM_HEADERS
from app.shared.auth.dependencies import (
    AuthenticatedUser,
    get_current_user,
    require_matching_user,
)
from app.shared.db.dependencies import get_async_db

threads_router = APIRouter(prefix="/api/v1/users/{user_id}/threads", tags=["threads"])
messages_router = APIRouter(
    prefix="/api/v1/users/{user_id}/threads/{thread_id}/messages",
    tags=["messages"],
)
chat_router = APIRouter(
    prefix="/api/v1/users/{user_id}/threads/{thread_id}/chat",
    tags=["chat"],
)


@threads_router.get("", response_model=list[ThreadResponse])
async def list_threads(
    user_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    _db: AsyncSession = Depends(get_async_db),
) -> list[ThreadResponse]:
    require_matching_user(user_id, current_user)
    threads = await service.list_threads(user_id)
    return [ThreadResponse.model_validate(t) for t in threads]


@threads_router.post("", response_model=ThreadCreateResponse, status_code=201)
async def create_thread(
    user_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    _db: AsyncSession = Depends(get_async_db),
) -> ThreadCreateResponse:
    require_matching_user(user_id, current_user)
    thread = await service.create_thread(user_id)
    return ThreadCreateResponse.model_validate(thread)


@messages_router.get("", response_model=list[MessageResponse])
async def list_messages(
    user_id: UUID,
    thread_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    _db: AsyncSession = Depends(get_async_db),
) -> list[MessageResponse]:
    require_matching_user(user_id, current_user)
    messages = await service.list_messages(user_id, thread_id)
    return [MessageResponse.model_validate(m) for m in messages]


@chat_router.post("")
async def chat(
    user_id: UUID,
    thread_id: UUID,
    body: ChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> StreamingResponse:
    require_matching_user(user_id, current_user)
    stream = service.stream_chat(user_id, thread_id, body.messages)
    return StreamingResponse(
        stream, media_type="text/event-stream", headers=STREAM_HEADERS
    )

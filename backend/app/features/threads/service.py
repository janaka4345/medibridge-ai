"""Backward-compatible re-exports. Prefer app.features.chat.service."""

from app.features.chat import service as chat_service
from app.features.chat.schemas import ThreadCreateResponse, ThreadResponse

list_threads = chat_service.list_threads
create_thread = chat_service.create_thread

__all__ = ["ThreadResponse", "ThreadCreateResponse", "list_threads", "create_thread"]

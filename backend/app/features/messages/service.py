"""Backward-compatible re-exports. Prefer app.features.chat.service."""

from app.features.chat import service as chat_service
from app.features.chat.schemas import MessageResponse

list_messages = chat_service.list_messages

__all__ = ["MessageResponse", "list_messages"]

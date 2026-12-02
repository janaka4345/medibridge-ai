"""Backward-compatible re-exports. Prefer app.features.chat.schemas."""

from app.features.chat.schemas import MessageResponse

__all__ = ["MessageResponse"]

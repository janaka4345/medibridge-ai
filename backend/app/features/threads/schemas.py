"""Backward-compatible re-exports. Prefer app.features.chat.schemas."""

from app.features.chat.schemas import ThreadCreateResponse, ThreadResponse

__all__ = ["ThreadCreateResponse", "ThreadResponse"]

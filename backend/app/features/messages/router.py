"""Backward-compatible re-exports. Prefer app.features.chat.router.messages_router."""

from app.features.chat.router import messages_router as router

__all__ = ["router"]

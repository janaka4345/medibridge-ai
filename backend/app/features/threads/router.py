"""Backward-compatible re-exports. Prefer app.features.chat.router.threads_router."""

from app.features.chat.router import threads_router as router

__all__ = ["router"]

"""Backward-compatible re-exports. Prefer app.features.chat.persistence.models."""

from app.features.chat.persistence.models import Message, Thread

__all__ = ["Message", "Thread"]

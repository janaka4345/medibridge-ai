"""Preflight must not hold Project FOR UPDATE across SSE (deadlock with stream TX)."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.features.deep_research.service import require_writable_project


@pytest.mark.asyncio
async def test_require_writable_preflight_uses_unlocked_project_read(
    monkeypatch,
) -> None:
    calls: list[str] = []

    class _FakeRepo:
        def __init__(self, _db: object) -> None:
            return None

        async def get_project_for_user(self, _user_id, _project_id) -> object:
            calls.append("for_user")
            return object()

        async def get_project_for_update(self, _user_id, _project_id) -> object:
            calls.append("for_update")
            raise AssertionError("preflight must not FOR UPDATE across SSE")

        async def assert_no_active_run(self, _project_id) -> None:
            calls.append("assert_active")

    monkeypatch.setattr(
        "app.features.deep_research.service.ProjectRepository",
        _FakeRepo,
    )

    await require_writable_project(AsyncMock(), uuid4(), uuid4())
    assert calls == ["for_user", "assert_active"]

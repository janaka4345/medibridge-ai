import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app


@pytest.mark.asyncio
async def test_health_endpoint() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_require_matching_user_forbidden() -> None:
    from app.shared.auth.dependencies import AuthenticatedUser, require_matching_user
    from fastapi import HTTPException

    current = AuthenticatedUser(
        id=uuid.UUID("00000000-0000-0000-0000-000000000001"), display_name="Dev"
    )
    other = uuid.UUID("00000000-0000-0000-0000-000000000099")

    with pytest.raises(HTTPException) as exc_info:
        require_matching_user(other, current)
    assert exc_info.value.status_code == 403

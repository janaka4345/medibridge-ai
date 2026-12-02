import uuid
from unittest.mock import AsyncMock

import pytest

from app.features.deep_research.persistence.repository import ProjectRepository
from app.features.deep_research.tests.conftest import OTHER_USER_ID
from app.shared.exceptions import NotFoundError


@pytest.mark.asyncio
async def test_create_list_and_get_project(client) -> None:
    create_response = await client.post(
        "/api/v1/research/projects",
        json={"title": "Market scan"},
    )
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["title"] == "Market scan"
    assert uuid.UUID(created["id"])
    assert created["current_final_document_id"] is None
    assert created["current_brief"] is None
    assert created["latest_run"] is None

    list_response = await client.get("/api/v1/research/projects")
    assert list_response.status_code == 200
    projects = list_response.json()
    assert len(projects) == 1
    assert projects[0]["id"] == created["id"]
    assert projects[0]["title"] == "Market scan"

    get_response = await client.get(f"/api/v1/research/projects/{created['id']}")
    assert get_response.status_code == 200
    detail = get_response.json()
    assert detail["id"] == created["id"]
    assert detail["current_final_document_id"] is None
    assert detail["current_brief"] is None
    assert detail["latest_run"] is None


@pytest.mark.asyncio
async def test_get_project_returns_404_for_non_owner(client, project_store) -> None:
    foreign = await project_store.create_project(None, OTHER_USER_ID, title="Secret")

    create_as_dev = await client.post(
        "/api/v1/research/projects",
        json={"title": "Mine"},
    )
    assert create_as_dev.status_code == 201

    response = await client.get(f"/api/v1/research/projects/{foreign.id}")
    assert response.status_code == 404

    list_response = await client.get("/api/v1/research/projects")
    assert list_response.status_code == 200
    titles = {p["title"] for p in list_response.json()}
    assert titles == {"Mine"}
    assert "Secret" not in titles


@pytest.mark.asyncio
async def test_create_project_defaults_title(client) -> None:
    response = await client.post("/api/v1/research/projects", json={})
    assert response.status_code == 201
    assert response.json()["title"] == "Untitled research"


@pytest.mark.asyncio
async def test_repository_get_project_for_user_raises_not_found() -> None:
    db = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    repo = ProjectRepository(db)

    with pytest.raises(NotFoundError, match="Project not found"):
        await repo.get_project_for_user(uuid.uuid4(), uuid.uuid4())

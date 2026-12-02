"""HTTP seam: Accept Brief → Run queued + enqueue (fake store, no live Celery/LLM)."""

import uuid

import pytest


def _user_turn(text: str) -> dict:
    return {
        "role": "user",
        "parts": [{"type": "text", "text": text}],
    }


@pytest.mark.asyncio
async def test_accept_pending_brief_returns_run_id_and_updates_project(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Accept me"},
    )
    assert create.status_code == 201
    project_id = uuid.UUID(create.json()["id"])
    brief_id = research_store.set_pending_brief(project_id)

    response = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert response.status_code == 200
    body = response.json()
    run_id = body["run_id"]
    assert uuid.UUID(run_id)

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.status_code == 200
    project = detail.json()
    assert project["current_brief"] == {"id": str(brief_id), "status": "accepted"}
    assert project["latest_run"] == {"id": run_id, "status": "queued"}
    assert research_store.enqueued_run_ids == [uuid.UUID(run_id)]


@pytest.mark.asyncio
async def test_accept_rejects_when_brief_not_pending_verification(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "No brief yet"},
    )
    project_id = create.json()["id"]

    response = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert response.status_code == 400
    assert "pending_verification" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_while_active_run_returns_409(client, research_store) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Double accept"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)

    first = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert first.status_code == 200

    # Simulate re-verify leaving a pending brief while the first Run is still active.
    research_store.set_pending_brief(project_id)
    second = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert second.status_code == 409
    assert "active" in second.json()["detail"].lower()
    assert research_store.enqueued_run_ids == [uuid.UUID(first.json()["run_id"])]


@pytest.mark.asyncio
async def test_scoping_while_active_run_returns_409_before_sse(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Frozen scoping"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)
    accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert accept.status_code == 200

    stream = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={"messages": [_user_turn("Can I clarify while running?")]},
    )
    assert stream.status_code == 409
    assert "active" in stream.json()["detail"].lower()
    assert "data:" not in stream.text

    messages = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    assert messages.status_code == 200
    assert messages.json() == []


@pytest.mark.asyncio
async def test_reads_allowed_while_run_active(client, research_store) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Reads ok"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)
    accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    run_id = accept.json()["run_id"]

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.status_code == 200
    assert detail.json()["latest_run"]["status"] == "queued"

    polled = await client.get(f"/api/v1/research/projects/{project_id}/runs/{run_id}")
    assert polled.status_code == 200
    body = polled.json()
    assert body["id"] == run_id
    assert body["status"] == "queued"
    assert body["project_id"] == str(project_id)

    research_store.set_run_status(uuid.UUID(run_id), "running")
    polled_running = await client.get(
        f"/api/v1/research/projects/{project_id}/runs/{run_id}"
    )
    assert polled_running.json()["status"] == "running"

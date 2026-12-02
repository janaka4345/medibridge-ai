"""HTTP seam: revise-brief versioning + re-run history (fake store, no live network)."""

import uuid

import pytest


@pytest.mark.asyncio
async def test_revise_brief_creates_draft_and_supersedes_prior_current(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Revise me"},
    )
    assert create.status_code == 201
    project_id = uuid.UUID(create.json()["id"])
    prior_brief_id = research_store.set_pending_brief(project_id)
    accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert accept.status_code == 200
    research_store.set_run_status(uuid.UUID(accept.json()["run_id"]), "completed")

    # Seed a message so revise must leave conversation history intact.
    await research_store.add_message(project_id, role="user", content="Scope EV batteries")

    revise = await client.post(f"/api/v1/research/projects/{project_id}/revise-brief")
    assert revise.status_code == 200
    body = revise.json()
    new_brief_id = uuid.UUID(body["brief_id"])
    assert new_brief_id != prior_brief_id

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.status_code == 200
    project = detail.json()
    assert project["current_brief"] == {
        "id": str(new_brief_id),
        "status": "draft",
    }
    assert research_store.brief_status(prior_brief_id) == "superseded"

    messages = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    assert messages.status_code == 200
    assert [m["content"] for m in messages.json()] == ["Scope EV batteries"]


@pytest.mark.asyncio
async def test_revise_brief_while_active_run_returns_409(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Busy revise"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)
    accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert accept.status_code == 200

    revise = await client.post(f"/api/v1/research/projects/{project_id}/revise-brief")
    assert revise.status_code == 409
    assert "active" in revise.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_after_revise_creates_new_run_keeps_prior_documents(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Re-run history"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)
    first_accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert first_accept.status_code == 200
    first_run_id = uuid.UUID(first_accept.json()["run_id"])
    research_store.set_run_status(first_run_id, "completed")
    prior_doc = research_store.register_document(
        project_id,
        first_run_id,
        kind="final_report",
        title="Prior final",
        html_bytes=b"<html>prior</html>",
    )
    prior_key = (
        await client.get(
            f"/api/v1/research/projects/{project_id}/documents/{prior_doc}"
        )
    ).json()["object_key"]

    revise = await client.post(f"/api/v1/research/projects/{project_id}/revise-brief")
    assert revise.status_code == 200
    research_store.set_pending_brief(project_id)

    second_accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    assert second_accept.status_code == 200
    second_run_id = uuid.UUID(second_accept.json()["run_id"])
    assert second_run_id != first_run_id
    assert research_store.enqueued_run_ids == [first_run_id, second_run_id]

    second_doc = research_store.register_document(
        project_id,
        second_run_id,
        kind="intermediate_report",
        title="New outline",
    )
    second_meta = await client.get(
        f"/api/v1/research/projects/{project_id}/documents/{second_doc}"
    )
    assert second_meta.status_code == 200
    second_key = second_meta.json()["object_key"]
    assert f"/runs/{first_run_id}/" in prior_key
    assert f"/runs/{second_run_id}/" in second_key
    assert prior_key != second_key

    listed = await client.get(f"/api/v1/research/projects/{project_id}/documents")
    assert listed.status_code == 200
    listed_ids = {d["id"] for d in listed.json()}
    assert str(prior_doc) in listed_ids
    assert str(second_doc) in listed_ids

    prior_content = await client.get(
        f"/api/v1/research/projects/{project_id}/documents/{prior_doc}/content"
    )
    assert prior_content.status_code == 200
    assert prior_content.content == b"<html>prior</html>"

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.json()["current_final_document_id"] == str(prior_doc)
    assert detail.json()["latest_run"] == {
        "id": str(second_run_id),
        "status": "queued",
    }


@pytest.mark.asyncio
async def test_failed_newer_run_does_not_displace_current_final(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Failed re-run"},
    )
    project_id = uuid.UUID(create.json()["id"])
    research_store.set_pending_brief(project_id)
    first_accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    first_run_id = uuid.UUID(first_accept.json()["run_id"])
    research_store.set_run_status(first_run_id, "completed")
    final_doc = research_store.register_document(
        project_id,
        first_run_id,
        kind="final_report",
        title="Completed final",
    )

    revise = await client.post(f"/api/v1/research/projects/{project_id}/revise-brief")
    assert revise.status_code == 200
    research_store.set_pending_brief(project_id)
    second_accept = await client.post(f"/api/v1/research/projects/{project_id}/accept")
    second_run_id = uuid.UUID(second_accept.json()["run_id"])
    research_store.set_run_status(second_run_id, "failed")

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.json()["current_final_document_id"] == str(final_doc)
    assert detail.json()["latest_run"]["status"] == "failed"

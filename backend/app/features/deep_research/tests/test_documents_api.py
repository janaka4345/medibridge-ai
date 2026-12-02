"""HTTP seam: Document registry list/get/content proxy (fake store, no MinIO)."""

import uuid

import pytest


@pytest.mark.asyncio
async def test_list_documents_newest_first_and_optional_run_filter(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Docs"},
    )
    project_id = uuid.UUID(create.json()["id"])
    run_a = research_store.add_completed_run(project_id)
    run_b = research_store.add_completed_run(project_id)
    older = research_store.register_document(
        project_id,
        run_a,
        kind="intermediate_report",
        title="Outline",
        created_offset_seconds=-10,
    )
    newer = research_store.register_document(
        project_id,
        run_b,
        kind="final_report",
        title="Final",
    )
    research_store.register_document(
        project_id,
        run_a,
        kind="final_report",
        title="Prior final",
        created_offset_seconds=-5,
    )

    all_docs = await client.get(f"/api/v1/research/projects/{project_id}/documents")
    assert all_docs.status_code == 200
    body = all_docs.json()
    assert [d["id"] for d in body][0] == str(newer)
    assert {d["kind"] for d in body} == {"final_report", "intermediate_report"}
    assert len(body) == 3

    filtered = await client.get(
        f"/api/v1/research/projects/{project_id}/documents",
        params={"run_id": str(run_a)},
    )
    assert filtered.status_code == 200
    filtered_ids = {d["id"] for d in filtered.json()}
    assert str(older) in filtered_ids
    assert str(newer) not in filtered_ids
    assert all(d["run_id"] == str(run_a) for d in filtered.json())


@pytest.mark.asyncio
async def test_get_document_metadata_and_content_proxy(client, research_store) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Proxy"},
    )
    project_id = uuid.UUID(create.json()["id"])
    run_id = research_store.add_completed_run(project_id)
    html = b"<!DOCTYPE html><html><body><h1>Report</h1></body></html>"
    doc_id = research_store.register_document(
        project_id,
        run_id,
        kind="final_report",
        title="Report",
        html_bytes=html,
    )

    meta = await client.get(
        f"/api/v1/research/projects/{project_id}/documents/{doc_id}"
    )
    assert meta.status_code == 200
    payload = meta.json()
    assert payload["id"] == str(doc_id)
    assert payload["kind"] == "final_report"
    assert payload["title"] == "Report"
    assert payload["content_type"] == "text/html; charset=utf-8"
    assert payload["byte_size"] == len(html)
    assert "object_key" in payload
    assert "url" not in payload

    content = await client.get(
        f"/api/v1/research/projects/{project_id}/documents/{doc_id}/content"
    )
    assert content.status_code == 200
    assert content.headers["content-type"].startswith("text/html")
    assert content.content == html


@pytest.mark.asyncio
async def test_document_content_wrong_project_or_missing_returns_404(
    client, research_store
) -> None:
    owned = await client.post(
        "/api/v1/research/projects",
        json={"title": "Owner"},
    )
    other = await client.post(
        "/api/v1/research/projects",
        json={"title": "Other"},
    )
    owned_id = uuid.UUID(owned.json()["id"])
    other_id = uuid.UUID(other.json()["id"])
    run_id = research_store.add_completed_run(owned_id)
    doc_id = research_store.register_document(
        owned_id,
        run_id,
        kind="final_report",
        title="Secret",
        html_bytes=b"<html>secret</html>",
    )

    wrong_project = await client.get(
        f"/api/v1/research/projects/{other_id}/documents/{doc_id}/content"
    )
    assert wrong_project.status_code == 404

    missing = await client.get(
        f"/api/v1/research/projects/{owned_id}/documents/{uuid.uuid4()}/content"
    )
    assert missing.status_code == 404

    listed = await client.get(f"/api/v1/research/projects/{owned_id}/documents")
    assert listed.status_code == 200
    assert [d["id"] for d in listed.json()] == [str(doc_id)]


@pytest.mark.asyncio
async def test_unregistered_object_keys_are_not_listed(client, research_store) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Scratch"},
    )
    project_id = uuid.UUID(create.json()["id"])
    run_id = research_store.add_completed_run(project_id)
    research_store.put_unregistered_object(
        f"users/x/projects/{project_id}/runs/{run_id}/scratch.txt",
        b"internal",
    )
    research_store.register_document(
        project_id,
        run_id,
        kind="final_report",
        title="Visible",
    )

    listed = await client.get(f"/api/v1/research/projects/{project_id}/documents")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["title"] == "Visible"


@pytest.mark.asyncio
async def test_current_final_document_id_from_latest_completed_final(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Current final"},
    )
    project_id = uuid.UUID(create.json()["id"])
    older_run = research_store.add_completed_run(project_id)
    older_final = research_store.register_document(
        project_id,
        older_run,
        kind="final_report",
        title="Older",
        created_offset_seconds=-20,
    )
    newer_run = research_store.add_completed_run(project_id)
    newer_final = research_store.register_document(
        project_id,
        newer_run,
        kind="final_report",
        title="Newer",
    )
    research_store.register_document(
        project_id,
        newer_run,
        kind="intermediate_report",
        title="Notes",
    )

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.status_code == 200
    assert detail.json()["current_final_document_id"] == str(newer_final)
    assert detail.json()["current_final_document_id"] != str(older_final)

    # Non-completed newer run does not displace current final.
    active = research_store.add_run(project_id, status="running")
    research_store.register_document(
        project_id,
        active,
        kind="intermediate_report",
        title="In progress",
    )
    detail2 = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail2.json()["current_final_document_id"] == str(newer_final)

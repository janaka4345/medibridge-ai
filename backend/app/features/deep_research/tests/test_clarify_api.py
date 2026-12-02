"""HTTP seam: clarify stream + Messages SoT (fake scoping, no live LLM)."""

import json
import uuid

import pytest


def _user_turn(text: str) -> dict:
    return {
        "role": "user",
        "parts": [{"type": "text", "text": text}],
    }


def _parse_sse_payloads(body: str) -> list[dict | str]:
    payloads: list[dict | str] = []
    for block in body.split("\n\n"):
        line = block.strip()
        if not line.startswith("data: "):
            continue
        data = line.removeprefix("data: ").strip()
        if data == "[DONE]":
            payloads.append("[DONE]")
        else:
            payloads.append(json.loads(data))
    return payloads


@pytest.mark.asyncio
async def test_clarify_turn_streams_ui_message_sse_with_clarification_outcome(
    client,
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Clarify me"},
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    response = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={"messages": [_user_turn("Research quantum computing")]},
    )
    assert response.status_code == 200
    assert response.headers["x-vercel-ai-ui-message-stream"] == "v1"
    assert response.headers["content-type"].startswith("text/event-stream")

    payloads = _parse_sse_payloads(response.text)
    types = [p["type"] if isinstance(p, dict) else p for p in payloads]

    assert "start" in types
    assert "text-start" in types
    assert "text-delta" in types
    assert "text-end" in types
    assert "data-scoping-outcome" in types
    assert "finish" in types
    assert payloads[-1] == "[DONE]"

    outcome = next(
        p
        for p in payloads
        if isinstance(p, dict) and p["type"] == "data-scoping-outcome"
    )
    assert outcome["data"] == {"kind": "clarification", "brief_id": None}


@pytest.mark.asyncio
async def test_clarify_success_persists_user_then_assistant_messages(client) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Persist order"},
    )
    project_id = create.json()["id"]

    empty = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    assert empty.status_code == 200
    assert empty.json() == []

    stream = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={"messages": [_user_turn("What about battery tech?")]},
    )
    assert stream.status_code == 200
    assert '"type":"finish"' in stream.text.replace(" ", "")

    listed = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    assert listed.status_code == 200
    messages = listed.json()
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "What about battery tech?"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"]
    assert uuid.UUID(messages[0]["id"])
    assert uuid.UUID(messages[1]["id"])


@pytest.mark.asyncio
async def test_clarify_stream_failure_keeps_user_message_only(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Fail stream"},
    )
    project_id = create.json()["id"]
    research_store.fail_next_stream = True

    stream = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={"messages": [_user_turn("Ambiguous topic")]},
    )
    assert stream.status_code == 200
    assert '"type":"error"' in stream.text.replace(" ", "")
    assert '"type":"data-scoping-outcome"' not in stream.text.replace(" ", "")

    listed = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    messages = listed.json()
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Ambiguous topic"


@pytest.mark.asyncio
async def test_clarify_uses_postgres_messages_not_body_history(
    client, research_store
) -> None:
    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "SoT history"},
    )
    project_id = create.json()["id"]

    # Seed a prior turn in Postgres Messages (SoT).
    await research_store.add_message(
        uuid.UUID(project_id), role="user", content="Prior stored question"
    )
    await research_store.add_message(
        uuid.UUID(project_id),
        role="assistant",
        content="Prior stored clarification",
    )

    stream = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={
            "messages": [
                _user_turn("FABRICATED history the agent must ignore"),
                _user_turn("Latest real question"),
            ]
        },
    )
    assert stream.status_code == 200

    # Fake scoping records the conversation it received.
    assert research_store.last_scoping_messages is not None
    contents = [m["content"] for m in research_store.last_scoping_messages]
    assert "Prior stored question" in contents
    assert "Prior stored clarification" in contents
    assert "Latest real question" in contents
    assert "FABRICATED history the agent must ignore" not in contents


@pytest.mark.asyncio
async def test_clarify_returns_404_for_non_owner(client, research_store) -> None:
    from app.features.deep_research.tests.conftest import OTHER_USER_ID

    foreign = await research_store.create_project(None, OTHER_USER_ID, title="Secret")
    response = await client.post(
        f"/api/v1/research/projects/{foreign.id}/chat",
        json={"messages": [_user_turn("Hello")]},
    )
    assert response.status_code == 404

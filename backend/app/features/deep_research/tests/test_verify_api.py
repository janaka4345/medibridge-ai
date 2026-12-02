"""HTTP seam: verify stream + Brief pending_verification (fake scoping, no live LLM)."""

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
async def test_verify_turn_streams_verification_outcome_with_brief_id(
    client, research_store
) -> None:
    research_store.scoping_mode = "verification"

    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Verify me"},
    )
    assert create.status_code == 201
    project_id = create.json()["id"]

    response = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={
            "messages": [
                _user_turn(
                    "Compare EV battery chemistries for EU passenger cars "
                    "2020-2025 for product managers."
                )
            ]
        },
    )
    assert response.status_code == 200

    payloads = _parse_sse_payloads(response.text)
    outcome = next(
        p
        for p in payloads
        if isinstance(p, dict) and p["type"] == "data-scoping-outcome"
    )
    assert outcome["data"]["kind"] == "verification"
    brief_id = outcome["data"]["brief_id"]
    assert brief_id is not None
    assert uuid.UUID(brief_id)

    deltas = [
        p["delta"]
        for p in payloads
        if isinstance(p, dict) and p["type"] == "text-delta"
    ]
    streamed = "".join(deltas)
    assert "product managers" in streamed.lower()

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["current_brief"] == {
        "id": brief_id,
        "status": "pending_verification",
    }


@pytest.mark.asyncio
async def test_verify_stream_failure_does_not_flip_brief_or_persist_assistant(
    client, research_store
) -> None:
    research_store.scoping_mode = "verification"
    research_store.fail_next_stream = True

    create = await client.post(
        "/api/v1/research/projects",
        json={"title": "Fail verify"},
    )
    project_id = create.json()["id"]

    stream = await client.post(
        f"/api/v1/research/projects/{project_id}/chat",
        json={"messages": [_user_turn("Scoped enough topic for a brief")]},
    )
    assert stream.status_code == 200
    assert '"type":"error"' in stream.text.replace(" ", "")
    assert '"type":"data-scoping-outcome"' not in stream.text.replace(" ", "")

    listed = await client.get(f"/api/v1/research/projects/{project_id}/messages")
    messages = listed.json()
    assert len(messages) == 1
    assert messages[0]["role"] == "user"

    detail = await client.get(f"/api/v1/research/projects/{project_id}")
    assert detail.json()["current_brief"] is None

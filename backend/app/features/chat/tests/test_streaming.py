import json

import pytest

from app.features.chat.streaming.agent_events import (
    TextDeltaEvent,
    ToolInputAvailableEvent,
    ToolInputStartEvent,
    ToolOutputAvailableEvent,
)
from app.features.chat.streaming.ui_message_stream import (
    STREAM_HEADERS,
    UIMessageStreamWriter,
    stream_agent_response_async_complete,
    stream_text_response_async_complete,
)


async def _chunks(*items: str):
    for item in items:
        yield item


@pytest.mark.asyncio
async def test_stream_text_response_on_complete_runs_before_finish() -> None:
    order: list[str] = []

    async def on_complete(text: str) -> None:
        order.append("on_complete")
        assert text == "Hello world"

    events: list[str] = []
    async for event in stream_text_response_async_complete(
        _chunks("Hello", " world"),
        on_complete=on_complete,
    ):
        events.append(event)
        if '"type":"finish"' in event.replace(" ", ""):
            order.append("finish")
        if event.strip() == "data: [DONE]":
            order.append("done")

    assert order == ["on_complete", "finish", "done"]


@pytest.mark.asyncio
async def test_stream_agent_response_on_complete_runs_before_finish() -> None:
    order: list[str] = []

    async def on_complete(text: str) -> None:
        order.append("on_complete")
        assert text == "Hello"

    events: list[str] = []
    async for event in stream_agent_response_async_complete(
        _agent_events(TextDeltaEvent(delta="Hello")),
        on_complete=on_complete,
    ):
        events.append(event)
        if '"type":"finish"' in event.replace(" ", ""):
            order.append("finish")
        if event.strip() == "data: [DONE]":
            order.append("done")

    assert order == ["on_complete", "finish", "done"]


@pytest.mark.asyncio
async def test_stream_text_response_emits_sse_events() -> None:
    events: list[str] = []
    async for event in stream_text_response_async_complete(_chunks("Hello", " world")):
        events.append(event)

    assert any('"type":"start"' in e.replace(" ", "") for e in events)
    assert any('"type":"text-delta"' in e.replace(" ", "") for e in events)
    assert any('"type":"finish"' in e.replace(" ", "") for e in events)
    assert events[-1].strip() == "data: [DONE]"


def test_stream_headers_include_protocol_version() -> None:
    assert STREAM_HEADERS["x-vercel-ai-ui-message-stream"] == "v1"


def test_writer_error_event_format() -> None:
    writer = UIMessageStreamWriter()
    event = writer.error("something failed")
    payload = json.loads(event.removeprefix("data: ").strip())
    assert payload["type"] == "error"
    assert payload["errorText"] == "something failed"


async def _agent_events(*items):
    for item in items:
        yield item


@pytest.mark.asyncio
async def test_stream_agent_response_emits_tool_and_text_events() -> None:
    events: list[str] = []
    async for event in stream_agent_response_async_complete(
        _agent_events(
            ToolInputStartEvent(
                tool_call_id="call_1",
                tool_name="search_personal_details",
            ),
            ToolInputAvailableEvent(
                tool_call_id="call_1",
                tool_name="search_personal_details",
                input={},
            ),
            ToolOutputAvailableEvent(
                tool_call_id="call_1",
                tool_name="search_personal_details",
                output={"Name": "Alex Rivera"},
            ),
            TextDeltaEvent(delta="You are Alex Rivera."),
        )
    ):
        events.append(event)

    joined = "".join(events).replace(" ", "")
    assert '"type":"tool-input-start"' in joined
    assert '"toolName":"search_personal_details"' in joined
    assert '"type":"tool-output-available"' in joined
    assert '"type":"text-start"' in joined
    assert '"type":"text-delta"' in joined
    assert '"type":"text-end"' in joined
    assert joined.index('"type":"text-start"') < joined.index('"type":"text-end"')
    assert joined.rindex('"type":"text-end"') < joined.rindex('"type":"finish-step"')
    assert events[-1].strip() == "data: [DONE]"

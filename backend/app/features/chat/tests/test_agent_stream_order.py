import pytest

from app.features.chat.streaming.agent_events import (
    TextDeltaEvent,
    ToolInputAvailableEvent,
    ToolInputStartEvent,
    ToolOutputAvailableEvent,
)
from app.features.chat.streaming.ui_message_stream import (
    stream_agent_response_async_complete,
)


async def _agent_events(*items):
    for item in items:
        yield item


@pytest.mark.asyncio
async def test_tool_events_stay_in_same_step() -> None:
    events: list[str] = []
    async for event in stream_agent_response_async_complete(
        _agent_events(
            ToolInputStartEvent(tool_call_id="call_1", tool_name="search"),
            ToolInputAvailableEvent(
                tool_call_id="call_1", tool_name="search", input={}
            ),
            ToolOutputAvailableEvent(
                tool_call_id="call_1", tool_name="search", output={"ok": True}
            ),
        )
    ):
        events.append(event)

    normalized = [
        line.strip() for line in "".join(events).split("data:") if line.strip()
    ]
    types = [
        __import__("json").loads(item)["type"]
        for item in normalized
        if item != "[DONE]"
    ]

    assert types == [
        "start",
        "start-step",
        "tool-input-start",
        "tool-input-available",
        "tool-output-available",
        "finish-step",
        "finish",
    ]


@pytest.mark.asyncio
async def test_text_only_stream_closes_text_before_finish_step() -> None:
    events: list[str] = []
    async for event in stream_agent_response_async_complete(
        _agent_events(TextDeltaEvent(delta="Hello"))
    ):
        events.append(event)

    normalized = [
        line.strip() for line in "".join(events).split("data:") if line.strip()
    ]
    types = [
        __import__("json").loads(item)["type"]
        for item in normalized
        if item != "[DONE]"
    ]

    assert types == [
        "start",
        "start-step",
        "text-start",
        "text-delta",
        "text-end",
        "finish-step",
        "finish",
    ]

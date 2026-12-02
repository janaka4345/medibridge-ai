import json

from langchain_core.messages import AIMessage, ToolMessage

from app.features.chat.streaming.agent_events import (
    AgentStreamParser,
    TextDeltaEvent,
    ToolInputAvailableEvent,
    ToolInputStartEvent,
    ToolOutputAvailableEvent,
)


def test_parser_emits_tool_events_from_tool_message() -> None:
    parser = AgentStreamParser()
    message = ToolMessage(
        content='{"Personal details": {"Name": "Alex Rivera"}}',
        tool_call_id="call_123",
        name="search_personal_details",
    )

    events = parser.parse(message)

    assert events[0] == ToolInputStartEvent(
        tool_call_id="call_123", tool_name="search_personal_details"
    )
    assert events[1] == ToolInputAvailableEvent(
        tool_call_id="call_123",
        tool_name="search_personal_details",
        input={},
    )
    assert events[2] == ToolOutputAvailableEvent(
        tool_call_id="call_123",
        tool_name="search_personal_details",
        output={"Personal details": {"Name": "Alex Rivera"}},
    )


def test_parser_emits_ai_text_without_tool_calls() -> None:
    parser = AgentStreamParser()
    events = parser.parse(AIMessage(content="Hello"))

    assert events == [TextDeltaEvent(delta="Hello")]


def test_parser_emits_tool_call_events_from_ai_message() -> None:
    parser = AgentStreamParser()
    message = AIMessage(
        content="",
        tool_calls=[
            {
                "id": "call_abc",
                "name": "search_personal_details",
                "args": {},
                "type": "tool_call",
            }
        ],
    )

    events = parser.parse(message)

    assert events == [
        ToolInputStartEvent(
            tool_call_id="call_abc", tool_name="search_personal_details"
        ),
        ToolInputAvailableEvent(
            tool_call_id="call_abc",
            tool_name="search_personal_details",
            input={},
        ),
    ]


def test_parser_does_not_duplicate_tool_output_events() -> None:
    parser = AgentStreamParser()
    message = ToolMessage(
        content=json.dumps({"ok": True}),
        tool_call_id="call_123",
        name="search_personal_details",
    )

    first = parser.parse(message)
    second = parser.parse(message)

    assert len(first) == 3
    assert second == []

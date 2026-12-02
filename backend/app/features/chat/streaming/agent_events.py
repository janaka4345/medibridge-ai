import json
from dataclasses import dataclass
from typing import Any, Literal

from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    ToolMessage,
)


@dataclass(frozen=True)
class TextDeltaEvent:
    kind: Literal["text-delta"] = "text-delta"
    delta: str = ""


@dataclass(frozen=True)
class ToolInputStartEvent:
    kind: Literal["tool-input-start"] = "tool-input-start"
    tool_call_id: str = ""
    tool_name: str = ""


@dataclass(frozen=True)
class ToolInputAvailableEvent:
    kind: Literal["tool-input-available"] = "tool-input-available"
    tool_call_id: str = ""
    tool_name: str = ""
    input: dict[str, Any] | None = None


@dataclass(frozen=True)
class ToolOutputAvailableEvent:
    kind: Literal["tool-output-available"] = "tool-output-available"
    tool_call_id: str = ""
    tool_name: str = ""
    output: Any = None


AgentStreamEvent = (
    TextDeltaEvent
    | ToolInputStartEvent
    | ToolInputAvailableEvent
    | ToolOutputAvailableEvent
)


def parse_tool_content(content: object) -> Any:
    if isinstance(content, dict):
        return content
    if isinstance(content, list):
        return content
    if isinstance(content, str):
        stripped = content.strip()
        if not stripped:
            return content
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return content
    return content


def _tool_call_id(tool_call: dict[str, Any]) -> str | None:
    tool_id = tool_call.get("id")
    return tool_id if isinstance(tool_id, str) and tool_id else None


def _tool_call_name(tool_call: dict[str, Any]) -> str | None:
    name = tool_call.get("name")
    return name if isinstance(name, str) and name else None


def _tool_call_args(tool_call: dict[str, Any]) -> dict[str, Any]:
    args = tool_call.get("args")
    if isinstance(args, dict):
        return args
    return {}


def _is_complete_tool_call(tool_call: dict[str, Any]) -> bool:
    tool_id = _tool_call_id(tool_call)
    name = _tool_call_name(tool_call)
    if not tool_id or not name:
        return False
    return "args" in tool_call


class AgentStreamParser:
    """Map LangGraph message stream chunks to UI stream events."""

    def __init__(self) -> None:
        self._previous_ai_text = ""
        self._emitted_tool_starts: set[str] = set()
        self._emitted_tool_inputs: set[str] = set()
        self._emitted_tool_outputs: set[str] = set()

    @property
    def has_text(self) -> bool:
        return bool(self._previous_ai_text)

    def parse(self, message: BaseMessage | object) -> list[AgentStreamEvent]:
        if isinstance(message, ToolMessage):
            return self._parse_tool_message(message)
        if isinstance(message, (AIMessage, AIMessageChunk)):
            return self._parse_ai_message(message)
        return []

    def _parse_tool_message(self, message: ToolMessage) -> list[AgentStreamEvent]:
        tool_call_id = message.tool_call_id
        if not tool_call_id or tool_call_id in self._emitted_tool_outputs:
            return []

        self._emitted_tool_outputs.add(tool_call_id)
        tool_name = message.name or "unknown_tool"
        events: list[AgentStreamEvent] = []

        if tool_call_id not in self._emitted_tool_starts:
            self._emitted_tool_starts.add(tool_call_id)
            events.append(
                ToolInputStartEvent(
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                )
            )

        if tool_call_id not in self._emitted_tool_inputs:
            self._emitted_tool_inputs.add(tool_call_id)
            events.append(
                ToolInputAvailableEvent(
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                    input={},
                )
            )

        events.append(
            ToolOutputAvailableEvent(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                output=parse_tool_content(message.content),
            )
        )
        return events

    def _parse_ai_message(
        self, message: AIMessage | AIMessageChunk
    ) -> list[AgentStreamEvent]:
        events: list[AgentStreamEvent] = []

        for tool_call in message.tool_calls or []:
            if not isinstance(tool_call, dict):
                continue

            tool_call_id = _tool_call_id(tool_call)
            tool_name = _tool_call_name(tool_call)
            if not tool_call_id or not tool_name:
                continue

            if tool_call_id not in self._emitted_tool_starts:
                self._emitted_tool_starts.add(tool_call_id)
                events.append(
                    ToolInputStartEvent(
                        tool_call_id=tool_call_id,
                        tool_name=tool_name,
                    )
                )

            if (
                _is_complete_tool_call(tool_call)
                and tool_call_id not in self._emitted_tool_inputs
            ):
                self._emitted_tool_inputs.add(tool_call_id)
                events.append(
                    ToolInputAvailableEvent(
                        tool_call_id=tool_call_id,
                        tool_name=tool_name,
                        input=_tool_call_args(tool_call),
                    )
                )

        if message.tool_calls:
            return events

        text = _extract_ai_text(message)
        if not text:
            return events

        if text.startswith(self._previous_ai_text):
            delta = text[len(self._previous_ai_text) :]
            self._previous_ai_text = text
        else:
            delta = text
            self._previous_ai_text = self._previous_ai_text + delta

        if delta:
            events.append(TextDeltaEvent(delta=delta))
        return events


def _extract_ai_text(message: AIMessage | AIMessageChunk) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return ""

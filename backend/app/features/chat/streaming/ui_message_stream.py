import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.features.chat.streaming.agent_events import (
    AgentStreamEvent,
    TextDeltaEvent,
    ToolInputAvailableEvent,
    ToolInputStartEvent,
    ToolOutputAvailableEvent,
)

logger = logging.getLogger(__name__)


def _sse_event(payload: dict | str) -> str:
    if isinstance(payload, str):
        return f"data: {payload}\n\n"
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


class UIMessageStreamWriter:
    def __init__(self) -> None:
        self.message_id = f"msg_{uuid.uuid4().hex}"
        self.text_id = f"text_{uuid.uuid4().hex}"
        self._started = False
        self._text_started = False
        self._finished = False

    def start(self) -> str:
        self._started = True
        return _sse_event({"type": "start", "messageId": self.message_id})

    def text_start(self) -> str:
        self._text_started = True
        return _sse_event({"type": "text-start", "id": self.text_id})

    def text_delta(self, delta: str) -> str:
        return _sse_event({"type": "text-delta", "id": self.text_id, "delta": delta})

    def text_end(self) -> str:
        return _sse_event({"type": "text-end", "id": self.text_id})

    def finish(self) -> str:
        self._finished = True
        return _sse_event({"type": "finish"})

    def done(self) -> str:
        return _sse_event("[DONE]")

    def error(self, error_text: str) -> str:
        return _sse_event({"type": "error", "errorText": error_text})

    def start_step(self) -> str:
        return _sse_event({"type": "start-step"})

    def finish_step(self) -> str:
        return _sse_event({"type": "finish-step"})

    def tool_input_start(self, tool_call_id: str, tool_name: str) -> str:
        return _sse_event(
            {
                "type": "tool-input-start",
                "toolCallId": tool_call_id,
                "toolName": tool_name,
            }
        )

    def tool_input_available(
        self, tool_call_id: str, tool_name: str, input_data: dict[str, Any]
    ) -> str:
        return _sse_event(
            {
                "type": "tool-input-available",
                "toolCallId": tool_call_id,
                "toolName": tool_name,
                "input": input_data,
            }
        )

    def tool_output_available(self, tool_call_id: str, output: Any) -> str:
        return _sse_event(
            {
                "type": "tool-output-available",
                "toolCallId": tool_call_id,
                "output": output,
            }
        )


STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "x-vercel-ai-ui-message-stream": "v1",
}


async def stream_text_response(
    text_chunks: AsyncIterator[str],
    on_complete: Callable[[str], None] | None = None,
) -> AsyncIterator[str]:
    writer = UIMessageStreamWriter()
    yield writer.start()
    yield writer.text_start()

    full_text = ""
    try:
        async for chunk in text_chunks:
            if chunk:
                full_text += chunk
                yield writer.text_delta(chunk)
    except Exception as exc:
        logger.exception("Stream failed")
        yield writer.error(str(exc))
        yield writer.finish()
        yield writer.done()
        return

    yield writer.text_end()
    yield writer.finish()
    yield writer.done()

    if on_complete and full_text:
        on_complete(full_text)


async def stream_text_response_async_complete(
    text_chunks: AsyncIterator[str],
    on_complete: Callable[[str], Awaitable[None]] | None = None,
) -> AsyncIterator[str]:
    writer = UIMessageStreamWriter()
    yield writer.start()
    yield writer.text_start()

    full_text = ""
    try:
        async for chunk in text_chunks:
            if chunk:
                full_text += chunk
                yield writer.text_delta(chunk)
    except Exception as exc:
        logger.exception("Stream failed")
        yield writer.error(str(exc))
        yield writer.finish()
        yield writer.done()
        return

    yield writer.text_end()

    if on_complete and full_text:
        await on_complete(full_text)

    yield writer.finish()
    yield writer.done()


def _agent_event_to_sse(writer: UIMessageStreamWriter, event: AgentStreamEvent) -> str:
    if isinstance(event, ToolInputStartEvent):
        return writer.tool_input_start(event.tool_call_id, event.tool_name)
    if isinstance(event, ToolInputAvailableEvent):
        return writer.tool_input_available(
            event.tool_call_id,
            event.tool_name,
            event.input or {},
        )
    if isinstance(event, ToolOutputAvailableEvent):
        return writer.tool_output_available(event.tool_call_id, event.output)
    if isinstance(event, TextDeltaEvent):
        return writer.text_delta(event.delta)
    raise TypeError(f"Unsupported agent stream event: {type(event)!r}")


async def stream_agent_response_async_complete(
    agent_events: AsyncIterator[AgentStreamEvent],
    on_complete: Callable[[str], Awaitable[None]] | None = None,
) -> AsyncIterator[str]:
    writer = UIMessageStreamWriter()
    yield writer.start()

    full_text = ""
    text_open = False
    in_step = False

    def close_text() -> str | None:
        nonlocal text_open
        if not text_open:
            return None
        text_open = False
        return writer.text_end()

    def close_step() -> str | None:
        nonlocal in_step
        if not in_step:
            return None
        in_step = False
        return writer.finish_step()

    def open_step() -> str:
        nonlocal in_step
        in_step = True
        return writer.start_step()

    try:
        async for event in agent_events:
            if isinstance(event, ToolInputStartEvent):
                if text_end := close_text():
                    yield text_end
                if step_end := close_step():
                    yield step_end
                yield open_step()
                yield _agent_event_to_sse(writer, event)
                continue

            if isinstance(event, ToolInputAvailableEvent):
                if not in_step:
                    yield open_step()
                yield _agent_event_to_sse(writer, event)
                continue

            if isinstance(event, ToolOutputAvailableEvent):
                if not in_step:
                    yield open_step()
                yield _agent_event_to_sse(writer, event)
                if step_end := close_step():
                    yield step_end
                continue

            if isinstance(event, TextDeltaEvent):
                if not in_step:
                    yield open_step()
                if not text_open:
                    yield writer.text_start()
                    text_open = True
                full_text += event.delta
                yield _agent_event_to_sse(writer, event)
                continue

            raise TypeError(f"Unsupported agent stream event: {type(event)!r}")
    except Exception as exc:
        logger.exception("Stream failed")
        yield writer.error(str(exc))
        if text_end := close_text():
            yield text_end
        if step_end := close_step():
            yield step_end
        yield writer.finish()
        yield writer.done()
        return

    if text_end := close_text():
        yield text_end
    if step_end := close_step():
        yield step_end

    if on_complete and full_text:
        await on_complete(full_text)

    yield writer.finish()
    yield writer.done()

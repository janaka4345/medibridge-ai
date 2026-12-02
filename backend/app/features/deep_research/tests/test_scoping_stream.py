"""SSE wire + scoping outcome + persist-order seams (no live LLM)."""

import asyncio
import json
from collections.abc import AsyncIterator

import pytest


async def _chunks(*items: str) -> AsyncIterator[str]:
    for item in items:
        yield item


@pytest.mark.asyncio
async def test_start_and_text_start_emit_before_slow_first_chunk() -> None:
    """Regression: clients must see SSE start while scoping LLM is still running."""
    from app.features.deep_research.schemas import ScopingOutcome
    from app.features.deep_research.streaming.ui_message_stream import (
        stream_scoping_response,
    )

    started = asyncio.Event()

    async def slow_chunks() -> AsyncIterator[str]:
        await started.wait()
        yield "Which geography?"

    stream = stream_scoping_response(
        slow_chunks(),
        outcome=ScopingOutcome(kind="clarification", brief_id=None),
    )
    first = await asyncio.wait_for(stream.__anext__(), timeout=1.0)
    second = await asyncio.wait_for(stream.__anext__(), timeout=1.0)
    assert '"type":"start"' in first.replace(" ", "")
    assert '"type":"text-start"' in second.replace(" ", "")
    started.set()
    rest: list[str] = []
    async for event in stream:
        rest.append(event)
    joined = "".join(rest).replace(" ", "")
    assert '"type":"text-delta"' in joined
    assert '"kind":"clarification"' in joined


@pytest.mark.asyncio
async def test_scoping_stream_emits_ui_message_sse_and_clarification_outcome() -> None:
    from app.features.deep_research.schemas import ScopingOutcome
    from app.features.deep_research.streaming.ui_message_stream import (
        STREAM_HEADERS,
        stream_scoping_response,
    )

    events: list[str] = []
    async for event in stream_scoping_response(
        _chunks("What geography", " should I focus on?"),
        outcome=ScopingOutcome(kind="clarification", brief_id=None),
    ):
        events.append(event)

    joined = "".join(events).replace(" ", "")
    assert STREAM_HEADERS["x-vercel-ai-ui-message-stream"] == "v1"
    assert '"type":"start"' in joined
    assert '"type":"text-start"' in joined
    assert '"type":"text-delta"' in joined
    assert '"type":"text-end"' in joined
    assert '"type":"data-scoping-outcome"' in joined
    assert '"kind":"clarification"' in joined
    assert '"brief_id":null' in joined
    assert '"type":"finish"' in joined
    assert events[-1].strip() == "data: [DONE]"

    # Outcome must land after text-end and before finish.
    assert joined.index('"type":"text-end"') < joined.index(
        '"type":"data-scoping-outcome"'
    )
    assert joined.index('"type":"data-scoping-outcome"') < joined.index(
        '"type":"finish"'
    )

    outcome_event = next(
        e for e in events if '"type":"data-scoping-outcome"' in e.replace(" ", "")
    )
    payload = json.loads(outcome_event.removeprefix("data: ").strip())
    assert payload["data"] == {"kind": "clarification", "brief_id": None}


@pytest.mark.asyncio
async def test_scoping_stream_persists_assistant_before_outcome_part() -> None:
    from app.features.deep_research.schemas import ScopingOutcome
    from app.features.deep_research.streaming.ui_message_stream import (
        stream_scoping_response,
    )

    order: list[str] = []

    async def on_complete(text: str) -> None:
        order.append("persist")
        assert text == "Need more detail"

    async for event in stream_scoping_response(
        _chunks("Need more detail"),
        outcome=ScopingOutcome(kind="clarification", brief_id=None),
        on_complete=on_complete,
    ):
        if '"type":"data-scoping-outcome"' in event.replace(" ", ""):
            order.append("outcome")
        if '"type":"finish"' in event.replace(" ", ""):
            order.append("finish")

    assert order == ["persist", "outcome", "finish"]


async def _failing_chunks() -> AsyncIterator[str]:
    yield "partial"
    raise RuntimeError("model blew up")


@pytest.mark.asyncio
async def test_scoping_stream_error_skips_outcome_and_persist() -> None:
    from app.features.deep_research.schemas import ScopingOutcome
    from app.features.deep_research.streaming.ui_message_stream import (
        stream_scoping_response,
    )

    persisted = False

    async def on_complete(_text: str) -> None:
        nonlocal persisted
        persisted = True

    events: list[str] = []
    async for event in stream_scoping_response(
        _failing_chunks(),
        outcome=ScopingOutcome(kind="clarification", brief_id=None),
        on_complete=on_complete,
    ):
        events.append(event)

    joined = "".join(events).replace(" ", "")
    assert '"type":"error"' in joined
    assert '"type":"data-scoping-outcome"' not in joined
    assert persisted is False
    assert events[-1].strip() == "data: [DONE]"


@pytest.mark.asyncio
async def test_scoping_stream_empty_text_skips_outcome_and_persist() -> None:
    from app.features.deep_research.schemas import ScopingOutcome
    from app.features.deep_research.streaming.ui_message_stream import (
        stream_scoping_response,
    )

    persisted = False

    async def on_complete(_text: str) -> None:
        nonlocal persisted
        persisted = True

    async def empty() -> AsyncIterator[str]:
        if False:  # pragma: no cover
            yield ""

    events: list[str] = []
    async for event in stream_scoping_response(
        empty(),
        outcome=ScopingOutcome(kind="clarification", brief_id=None),
        on_complete=on_complete,
    ):
        events.append(event)

    joined = "".join(events).replace(" ", "")
    assert '"type":"error"' in joined
    assert '"type":"data-scoping-outcome"' not in joined
    assert persisted is False

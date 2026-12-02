import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable

from app.features.deep_research.schemas import ScopingOutcome

logger = logging.getLogger(__name__)

CompleteFn = Callable[[str], Awaitable[ScopingOutcome | None]]


def _sse_event(payload: dict | str) -> str:
    if isinstance(payload, str):
        return f"data: {payload}\n\n"
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


class UIMessageStreamWriter:
    def __init__(self) -> None:
        self.message_id = f"msg_{uuid.uuid4().hex}"
        self.text_id = f"text_{uuid.uuid4().hex}"

    def start(self) -> str:
        return _sse_event({"type": "start", "messageId": self.message_id})

    def text_start(self) -> str:
        return _sse_event({"type": "text-start", "id": self.text_id})

    def text_delta(self, delta: str) -> str:
        return _sse_event({"type": "text-delta", "id": self.text_id, "delta": delta})

    def text_end(self) -> str:
        return _sse_event({"type": "text-end", "id": self.text_id})

    def scoping_outcome(self, outcome: ScopingOutcome) -> str:
        return _sse_event(
            {
                "type": "data-scoping-outcome",
                "data": outcome.model_dump(mode="json"),
            }
        )

    def finish(self) -> str:
        return _sse_event({"type": "finish"})

    def done(self) -> str:
        return _sse_event("[DONE]")

    def error(self, error_text: str) -> str:
        return _sse_event({"type": "error", "errorText": error_text})


STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
    "x-vercel-ai-ui-message-stream": "v1",
}


async def stream_scoping_response(
    text_chunks: AsyncIterator[str],
    outcome: ScopingOutcome,
    on_complete: CompleteFn | None = None,
) -> AsyncIterator[str]:
    """Stream clarify/verify prose then emit ``data-scoping-outcome`` before finish.

    ``on_complete`` may return a replacement ``ScopingOutcome`` (e.g. with
    ``brief_id`` after persistence). Returning ``None`` keeps ``outcome``.
    """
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
        logger.exception("Scoping stream failed")
        yield writer.error(str(exc))
        yield writer.finish()
        yield writer.done()
        return

    if not full_text:
        yield writer.error("Scoping produced no assistant text")
        yield writer.finish()
        yield writer.done()
        return

    yield writer.text_end()

    final_outcome = outcome
    if on_complete:
        try:
            replacement = await on_complete(full_text)
        except Exception as exc:
            logger.exception("Scoping completion writes failed")
            yield writer.error(str(exc))
            yield writer.finish()
            yield writer.done()
            return
        if replacement is not None:
            final_outcome = replacement

    yield writer.scoping_outcome(final_outcome)
    yield writer.finish()
    yield writer.done()

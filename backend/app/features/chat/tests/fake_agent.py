import uuid
from collections.abc import AsyncIterator
from typing import Any


class FakeAgent:
    """Deterministic agent for tests — never calls a real LLM."""

    def __init__(self, response_text: str = "Hello from fake agent") -> None:
        self.response_text = response_text
        self.astream_calls: list[dict[str, Any]] = []
        self.ainvoke_calls: list[dict[str, Any]] = []

    async def astream(
        self,
        input_data: dict,
        config: dict | None = None,
        stream_mode: list[str] | None = None,
    ) -> AsyncIterator[tuple[str, object]]:
        self.astream_calls.append({"input": input_data, "config": config})
        chunk = type("Chunk", (), {"content": self.response_text})()
        yield "messages", chunk

    async def ainvoke(self, input_data: dict, config: dict | None = None) -> dict:
        self.ainvoke_calls.append({"input": input_data, "config": config})
        message = type("Message", (), {"content": self.response_text})()
        return {"messages": [message]}

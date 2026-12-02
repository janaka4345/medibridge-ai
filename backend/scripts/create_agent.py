"""Minimal example: create_agent with one tool + custom middleware.

Run from backend/:
  uv run python scripts/create_agent.py
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ModelRequest,
    ModelResponse,
)
from langchain.messages import ToolMessage
from langchain.tools.tool_node import ToolCallRequest
from langchain_core.tools import tool
from langgraph.types import Command

# from app.shared.config import get_settings


@tool
def get_weather(location: str) -> str:
    """Get current weather for a location.

    Args:
        location: City name
    """
    return f"Weather in {location}: Sunny, 72F"


class CustomMiddleware(AgentMiddleware):
    """Logs each middleware hook so you can see where it runs."""

    def before_agent(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        print(f"[custommiddleware] before_agent  messages={len(state['messages'])}")
        return None

    def before_model(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        print(f"[custommiddleware] before_model  messages={len(state['messages'])}")
        return None

    def wrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        print("[custommiddleware] wrap_model_call  → calling model")
        print(request)
        response = handler(request)
        print("[custommiddleware] wrap_model_call  ← model returned")
        return response

    def after_model(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        print(f"[custommiddleware] after_model   messages={len(state['messages'])}")
        return None

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command],
    ) -> ToolMessage | Command:
        name = request.tool_call["name"]
        print(f"[custommiddleware] wrap_tool_call  → {name}")
        result = handler(request)
        print(f"[custommiddleware] wrap_tool_call  ← {name} done")
        return result

    def after_agent(self, state: AgentState, runtime: Any) -> dict[str, Any] | None:
        print(f"[custommiddleware] after_agent   messages={len(state['messages'])}")
        return None


def custommiddleware() -> CustomMiddleware:
    return CustomMiddleware()


# settings = get_settings()

agent = create_agent(
    model="openai:gpt-4o-mini",
    tools=[get_weather],
    system_prompt="You are a helpful assistant. Use tools when needed. Keep replies short.",
    middleware=[custommiddleware()],
)


if __name__ == "__main__":
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "What's the weather in Paris?"}]}
    )
    print(result["messages"][-1].content)

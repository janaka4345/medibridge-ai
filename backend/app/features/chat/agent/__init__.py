"""Chat agent runtime and factory."""

from app.features.chat.agent.runtime import (
    AgentRuntime,
    get_agent_runtime,
    set_agent_runtime,
)

__all__ = ["AgentRuntime", "get_agent_runtime", "set_agent_runtime"]


def get_chat_agent():
    """Backward-compatible alias."""
    return get_agent_runtime().agent

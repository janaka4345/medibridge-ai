import logging
from typing import Any

from langgraph.checkpoint.memory import MemorySaver

from app.features.chat.agent.factory import (
    AgentConfig,
    agent_config_from_settings,
    build_chat_agent,
)
from app.shared.config import Settings, get_settings

logger = logging.getLogger(__name__)


class AgentRuntime:
    """Manages the chat agent lifecycle and optional LangGraph persistence."""

    def __init__(self) -> None:
        self._agent: Any | None = None
        self._checkpointer: Any | None = None

    def initialize(self, settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        checkpointer = None

        if settings.enable_langgraph_checkpointer:
            try:
                from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

                self._checkpointer = AsyncPostgresSaver.from_conn_string(
                    settings.database_url
                )
                checkpointer = self._checkpointer
                logger.info("LangGraph Postgres checkpointer enabled")
            except ImportError:
                logger.warning(
                    "langgraph-checkpoint-postgres not installed; falling back to MemorySaver"
                )
                checkpointer = MemorySaver()
            except Exception:
                logger.exception(
                    "Failed to initialize Postgres checkpointer; using MemorySaver"
                )
                checkpointer = MemorySaver()

        config = agent_config_from_settings(settings, checkpointer=checkpointer)
        self._agent = build_chat_agent(config)
        logger.info("Chat agent initialized")

    @property
    def agent(self) -> Any:
        if self._agent is None:
            raise RuntimeError("AgentRuntime not initialized")
        return self._agent

    async def shutdown(self) -> None:
        if self._checkpointer is not None and hasattr(self._checkpointer, "close"):
            await self._checkpointer.close()


_runtime: AgentRuntime | None = None


def get_agent_runtime() -> AgentRuntime:
    global _runtime
    if _runtime is None:
        _runtime = AgentRuntime()
        _runtime.initialize()
    return _runtime


def set_agent_runtime(runtime: AgentRuntime) -> None:
    global _runtime
    _runtime = runtime

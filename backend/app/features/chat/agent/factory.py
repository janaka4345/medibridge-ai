from dataclasses import dataclass
from typing import Any

from deepagents import create_deep_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.store.base import BaseStore

from app.features.chat.agent.tools import build_agent_tools
from app.shared.config import Settings


@dataclass
class AgentConfig:
    model_name: str
    api_key: str
    system_prompt: str
    checkpointer: BaseCheckpointSaver | None = None
    store: BaseStore | None = None
    tools: list[Any] | None = None


def build_chat_agent(config: AgentConfig):
    model = ChatOpenAI(
        model=config.model_name,
        api_key=config.api_key,
        streaming=True,
    )
    kwargs: dict[str, Any] = {
        "model": model,
        "system_prompt": config.system_prompt,
    }
    if config.tools:
        kwargs["tools"] = config.tools
    if config.checkpointer:
        kwargs["checkpointer"] = config.checkpointer
    if config.store:
        kwargs["store"] = config.store
    return create_deep_agent(**kwargs)


def agent_config_from_settings(
    settings: Settings,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
) -> AgentConfig:
    tools = build_agent_tools(settings)
    return AgentConfig(
        model_name=settings.openai_model,
        api_key=settings.openai_api_key,
        system_prompt=settings.agent_system_prompt,
        checkpointer=checkpointer,
        store=store,
        tools=tools or None,
    )

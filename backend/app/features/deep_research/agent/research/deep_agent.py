"""Deep research agent via create_deep_agent (no interrupt_on)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from deepagents import create_deep_agent

from app.features.deep_research.agent.research.prompts import RESEARCH_INSTRUCTIONS
from app.features.deep_research.agent.research.tools import (
    ThinkTool,
    build_tavily_search_tool,
)
from app.features.deep_research.storage.minio_backend import (
    build_research_filesystem_backend,
)

RESEARCH_SUBAGENT = {
    "name": "web-researcher",
    "description": (
        "Researches a focused question on the web and returns a concise "
        "summary with source URLs."
    ),
    "system_prompt": (
        "You are a focused web researcher. Use tavily_search and think_tool. "
        "Return findings with source URLs. Do not write the final report."
    ),
}


def build_deep_research_agent(
    *,
    model: str | Any,
    user_id: UUID | str,
    project_id: UUID | str,
    run_id: UUID | str,
    tavily_api_key: str,
    minio_bucket: str,
    minio_endpoint: str,
    minio_access_key: str,
    minio_secret_key: str,
    checkpointer: Any | None = None,
    tavily_client: Any | None = None,
) -> Any:
    """Build the deep research agent with MinIO backend and hardened Tavily."""
    tavily = build_tavily_search_tool(
        client=tavily_client,
        api_key=tavily_api_key if tavily_client is None else None,
    )
    backend = build_research_filesystem_backend(
        user_id=user_id,
        project_id=project_id,
        run_id=run_id,
        bucket=minio_bucket,
        endpoint_url=minio_endpoint,
        access_key=minio_access_key,
        secret_key=minio_secret_key,
    )
    kwargs: dict[str, Any] = {
        "model": model,
        "tools": [tavily, ThinkTool],
        "system_prompt": RESEARCH_INSTRUCTIONS,
        "subagents": [
            {
                **RESEARCH_SUBAGENT,
                "tools": [tavily, ThinkTool],
            }
        ],
        "backend": backend,
    }
    if checkpointer is not None:
        kwargs["checkpointer"] = checkpointer
    # Product lock: never pass interrupt_on.
    return create_deep_agent(**kwargs)


def make_deep_research_node(agent: Any) -> Any:
    """Wrap a compiled deep agent as a Research graph node."""

    def deep_research_agent(state: dict[str, Any]) -> dict[str, Any]:
        result = agent.invoke({"messages": state.get("messages") or []})
        return {"messages": result.get("messages") or []}

    return deep_research_agent

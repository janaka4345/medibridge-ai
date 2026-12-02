"""Minimal example: create_agent as a LangGraph node (subgraph).

Flow: START -> classify -> (route) -> email_agent | END

Run from backend/:
  uv run python scripts/test_middleware.py
"""

from __future__ import annotations

from typing import Literal

from langchain.agents import AgentState, create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from app.shared.config import get_settings

# ---------------------------------------------------------------------------
# Tools (stubs)
# ---------------------------------------------------------------------------


@tool
def read_email(email_id: str) -> str:
    """Read an email by id."""
    return f"[stub] Email {email_id}: Meeting tomorrow at 10am. Please confirm."


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email. Requires human approval when HITL middleware is enabled."""
    return f"[stub] Sent to {to!r} subject={subject!r} body={body!r}"


# ---------------------------------------------------------------------------
# Classify + route (deterministic parent graph)
# ---------------------------------------------------------------------------


def _looks_like_email(state: AgentState) -> bool:
    last = state["messages"][-1]
    text = last.content if isinstance(last.content, str) else str(last.content)
    return any(k in text.lower() for k in ("email", "inbox", "send", "reply"))


def classify_node(state: AgentState) -> dict:
    """Deterministic pre-step before routing (no LLM)."""
    intent = "email" if _looks_like_email(state) else "other"
    print(f"[classify] intent={intent!r}")
    return {}


def route(state: AgentState) -> Literal["email_agent", "__end__"]:
    return "email_agent" if _looks_like_email(state) else END


# ---------------------------------------------------------------------------
# Agent as graph node
# ---------------------------------------------------------------------------

settings = get_settings()

# Set True to pause before send_email (needs checkpointer + resume).
ENABLE_HITL = False

email_agent = create_agent(
    model=f"openai:{settings.openai_model}",
    tools=[read_email, send_email],
    system_prompt=(
        "You handle email tasks. Use read_email / send_email when needed. "
        "Keep replies short."
    ),
    middleware=(
        [HumanInTheLoopMiddleware(interrupt_on={"send_email": True})]
        if ENABLE_HITL
        else []
    ),
)

checkpointer = MemorySaver() if ENABLE_HITL else None

graph = (
    StateGraph(AgentState)
    .add_node("classify", classify_node)
    .add_node("email_agent", email_agent)  # compiled agent = subgraph node
    .add_edge(START, "classify")
    .add_conditional_edges("classify", route)
    .add_edge("email_agent", END)
    .compile(checkpointer=checkpointer)
)


# ---------------------------------------------------------------------------
# Demo
# ---------------------------------------------------------------------------


def _print_messages(result: dict) -> None:
    for msg in result.get("messages", []):
        role = getattr(msg, "type", type(msg).__name__)
        content = getattr(msg, "content", msg)
        print(f"\n[{role}]\n{content}")


def run_without_hitl() -> None:
    result = graph.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Read email id '42', then send a short reply confirming.",
                }
            ]
        }
    )
    _print_messages(result)


def run_with_hitl() -> None:
    config = {"configurable": {"thread_id": "email-demo-1"}}
    result = graph.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": "Read email id '42', then send a short reply confirming.",
                }
            ]
        },
        config=config,
    )

    # If HITL interrupted on send_email, approve and resume.
    if "__interrupt__" in result:
        print("\n[hitl] interrupted — approving send_email")
        result = graph.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config)
    _print_messages(result)


if __name__ == "__main__":
    if ENABLE_HITL:
        run_with_hitl()
    else:
        run_without_hitl()

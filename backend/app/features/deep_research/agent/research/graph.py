"""Research graph assembly: prepare → deep → extract → final report → persist."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.features.deep_research.agent.research.adapters import (
    extract_research_output,
    prepare_research_input,
)
from app.features.deep_research.agent.research.report import (
    final_report_generation,
    persist_outputs,
)
from app.features.deep_research.agent.research.state import ResearchState
from app.features.deep_research.storage.object_store import ObjectStore

DeepResearchFn = Callable[[dict[str, Any]], dict[str, Any]]


def final_report_node_has_search_tools() -> bool:
    """Final report synthesizes from findings only — never bound to web search."""
    return False


def build_research_graph(
    *,
    deep_research_fn: DeepResearchFn,
    store: Any,
    objects: ObjectStore,
    checkpointer: Any | None = None,
):
    """Compile the Research graph. Inject ``deep_research_fn`` for unit tests."""

    def persist_node(state: ResearchState) -> dict[str, Any]:
        # Register intermediate + final while Run is still ``running``.
        return persist_outputs(
            state, store=store, objects=objects, publish_intermediate=True
        )

    graph = StateGraph(ResearchState)
    graph.add_node("prepare_research_input", prepare_research_input)
    graph.add_node("deep_research_agent", deep_research_fn)
    graph.add_node("extract_research_output", extract_research_output)
    graph.add_node("final_report_generation", final_report_generation)
    graph.add_node("persist_outputs", persist_node)

    graph.add_edge(START, "prepare_research_input")
    graph.add_edge("prepare_research_input", "deep_research_agent")
    graph.add_edge("deep_research_agent", "extract_research_output")
    graph.add_edge("extract_research_output", "final_report_generation")
    graph.add_edge("final_report_generation", "persist_outputs")
    graph.add_edge("persist_outputs", END)

    if checkpointer is not None:
        return graph.compile(checkpointer=checkpointer)
    return graph.compile()

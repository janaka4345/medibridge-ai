from langgraph.graph import END, START, StateGraph

from app.features.deep_research.agent.scoping.brief import (
    BriefFn,
    make_write_research_brief,
    present_verification,
)
from app.features.deep_research.agent.scoping.clarify import (
    ClarifyFn,
    make_clarify_with_user,
    route_after_clarify,
)
from app.features.deep_research.agent.scoping.state import ScopingState


def build_scoping_graph(clarify_fn: ClarifyFn, brief_fn: BriefFn):
    """Compile the Scoping graph (no checkpointer — Postgres Messages are SoT)."""
    graph = StateGraph(ScopingState)
    graph.add_node("clarify_with_user", make_clarify_with_user(clarify_fn))
    graph.add_node("write_research_brief", make_write_research_brief(brief_fn))
    graph.add_node("present_verification", present_verification)


    graph.add_edge(START, "clarify_with_user")
    graph.add_conditional_edges(
        "clarify_with_user",
        route_after_clarify,
        {
            "__end__": END,
            "write_research_brief": "write_research_brief",
        },
    )
    graph.add_edge("write_research_brief", "present_verification")
    graph.add_edge("present_verification", END)
    return graph.compile()

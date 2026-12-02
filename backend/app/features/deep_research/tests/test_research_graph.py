"""Research graph seam with injectable fake deep-research node (no live Tavily)."""

from uuid import uuid4

from langchain_core.messages import AIMessage

from app.features.deep_research.agent.research.graph import build_research_graph
from app.features.deep_research.storage.object_store import MemoryObjectStore
from app.features.deep_research.worker import StubResearchStore


def test_research_graph_runs_prepare_extract_report_persist_with_fake_deep() -> None:
    user_id = uuid4()
    project_id = uuid4()
    run_id = uuid4()
    brief_id = uuid4()
    store = StubResearchStore()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=brief_id,
        status="running",
    )
    objects = MemoryObjectStore()
    deep_calls: list[dict] = []

    def fake_deep(state: dict) -> dict:
        deep_calls.append(state)
        # Ensure prepare ran: last message should mention research_brief.
        messages = state.get("messages") or []
        assert messages, "prepare_research_input must add a HumanMessage"
        return {
            "messages": [
                AIMessage(
                    content=(
                        "## Findings\n"
                        "### Finding: LFP adoption\n"
                        "Summary: LFP share grew in EU passenger EVs.\n"
                        "Sources:\n"
                        "- https://example.com/lfp (Example Energy)\n"
                    )
                )
            ]
        }

    graph = build_research_graph(
        deep_research_fn=fake_deep,
        store=store,
        objects=objects,
    )
    result = graph.invoke(
        {
            "research_brief": "Compare EV battery chemistries for EU PMs.",
            "messages": [],
            "findings": [],
            "errors": [],
            "report_theme": "clinical",
            "report_title": "Battery report",
            "user_id": str(user_id),
            "project_id": str(project_id),
            "run_id": str(run_id),
            "project_label": "Batteries",
            "run_label": str(run_id),
            "brief_label": str(brief_id),
        }
    )

    assert deep_calls, "deep research node should run"
    assert len(result["findings"]) >= 1
    assert result["findings"][0]["topic"]
    assert result.get("final_report")  # MinIO object key pointer
    docs = store.list_documents(project_id)
    assert any(d.kind == "final_report" for d in docs)
    assert any(d.kind == "intermediate_report" for d in docs)
    final = next(d for d in docs if d.kind == "final_report")
    assert result["final_report"] == final.object_key
    html = objects.get_bytes(final.object_key)
    assert html is not None
    assert b'data-report-theme="clinical"' in html
    assert objects.get_bytes(final.object_key) is not None


def test_final_report_node_does_not_receive_search_tools() -> None:
    """Graph builder exposes final_report without search tool binding."""
    from app.features.deep_research.agent.research.graph import (
        final_report_node_has_search_tools,
    )

    assert final_report_node_has_search_tools() is False

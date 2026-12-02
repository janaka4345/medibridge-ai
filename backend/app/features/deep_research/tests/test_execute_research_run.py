"""Worker seam: execute_research_run status machine + fake graph (no live Tavily)."""

from uuid import uuid4

from celery.exceptions import SoftTimeLimitExceeded
from langchain_core.messages import AIMessage

from app.features.deep_research.agent.research.graph import build_research_graph
from app.features.deep_research.storage.object_store import MemoryObjectStore
from app.features.deep_research.worker import (
    StubResearchStore,
    execute_research_run,
)


def _seed(store: StubResearchStore, *, status: str = "queued"):
    user_id = uuid4()
    project_id = uuid4()
    brief_id = uuid4()
    run_id = uuid4()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=brief_id,
        status=status,
        brief_content="Compare EV batteries for EU product managers.",
        report_theme="financial",
        project_title="Batteries",
        thread_id=f"research-run-{run_id}",
    )
    return run_id, user_id, project_id, brief_id


def _fake_deep(_state: dict) -> dict:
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


def test_execute_research_run_completes_and_registers_themed_final() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id, _user_id, project_id, _brief_id = _seed(store)

    execute_research_run(
        run_id,
        store=store,
        objects=objects,
        deep_research_fn=_fake_deep,
    )

    run = store.get_run(run_id)
    assert run is not None
    assert run.status == "completed"
    assert store.status_history[run_id] == ["queued", "running", "completed"]
    docs = store.list_documents(project_id)
    assert any(d.kind == "final_report" for d in docs)
    assert any(d.kind == "intermediate_report" for d in docs)
    final = next(d for d in docs if d.kind == "final_report")
    html = objects.get_bytes(final.object_key).decode("utf-8")
    assert 'data-report-theme="financial"' in html


def test_execute_research_run_marks_failed_when_graph_raises() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id, *_ = _seed(store)

    def boom(_state: dict) -> dict:
        raise RuntimeError("graph blew up")

    execute_research_run(
        run_id,
        store=store,
        objects=objects,
        deep_research_fn=boom,
    )

    assert store.get_run(run_id).status == "failed"


def test_execute_research_run_marks_timed_out_on_soft_limit() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id, *_ = _seed(store)

    def slow(_state: dict) -> dict:
        raise SoftTimeLimitExceeded()

    execute_research_run(
        run_id,
        store=store,
        objects=objects,
        deep_research_fn=slow,
    )

    assert store.get_run(run_id).status == "timed_out"


def test_execute_research_run_idempotent_on_terminal() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id, *_ = _seed(store, status="completed")

    execute_research_run(
        run_id,
        store=store,
        objects=objects,
        deep_research_fn=_fake_deep,
    )

    assert store.get_run(run_id).status == "completed"
    assert store.list_documents(store.get_run(run_id).project_id) == []

"""persist_outputs seam: assemble HTML → ObjectStore → Document registry."""

from uuid import uuid4

from app.features.deep_research.agent.research.report import persist_outputs
from app.features.deep_research.storage.object_store import MemoryObjectStore
from app.features.deep_research.worker import StubResearchStore


def _base_state(**overrides):
    user_id = uuid4()
    project_id = uuid4()
    run_id = uuid4()
    brief_id = uuid4()
    state = {
        "research_brief": "Compare EV batteries",
        "messages": [],
        "findings": [
            {
                "topic": "LFP adoption",
                "summary": "LFP share grew in EU passenger EVs.",
                "sources": [
                    {"url": "https://example.com/lfp", "title": "Example Energy"},
                ],
            }
        ],
        "final_sections_html": (
            "<h2>Findings</h2><p>LFP share grew in EU passenger EVs.</p>"
            "<h2>Implications</h2><p>Product managers should track LFP.</p>"
            "<h2>Outlook</h2><p>Further growth expected.</p>"
        ),
        "sources_html": (
            '<ul class="source-list">'
            '<li><a href="https://example.com/lfp">Example Energy</a></li>'
            "</ul>"
        ),
        "report_theme": "technical",
        "report_title": "EV Battery Chemistries",
        "errors": [],
        "user_id": str(user_id),
        "project_id": str(project_id),
        "run_id": str(run_id),
        "project_label": "Batteries",
        "run_label": str(run_id),
        "brief_label": str(brief_id),
    }
    state.update(overrides)
    return state, user_id, project_id, run_id


def test_persist_outputs_registers_final_report_with_brief_theme() -> None:
    state, user_id, project_id, run_id = _base_state()
    store = StubResearchStore()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=uuid4(),
        status="running",
    )
    objects = MemoryObjectStore()

    result = persist_outputs(state, store=store, objects=objects)

    assert result.get("final_report")  # object key pointer, not HTML body
    docs = store.list_documents(project_id)
    finals = [d for d in docs if d.kind == "final_report"]
    assert len(finals) == 1
    doc = finals[0]
    assert result["final_report"] == doc.object_key
    html = objects.get_bytes(doc.object_key)
    assert html is not None
    text = html.decode("utf-8")
    assert 'data-report-theme="technical"' in text
    assert "EV Battery Chemistries" in text


def test_persist_outputs_can_register_intermediate_report() -> None:
    state, user_id, project_id, run_id = _base_state(
        intermediate_sections_html="<h2>Draft</h2><p>Early notes.</p>"
        "<h2>More</h2><p>Still drafting.</p><h2>Next</h2><p>TBD</p>",
        intermediate_title="Intermediate notes",
    )
    store = StubResearchStore()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=uuid4(),
        status="running",
    )
    objects = MemoryObjectStore()

    persist_outputs(state, store=store, objects=objects, publish_intermediate=True)

    kinds = {d.kind for d in store.list_documents(project_id)}
    assert "intermediate_report" in kinds
    assert "final_report" in kinds


def test_persist_outputs_unknown_theme_falls_back_to_neutral() -> None:
    state, user_id, project_id, run_id = _base_state(report_theme="not-a-pack")
    store = StubResearchStore()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=uuid4(),
        status="running",
    )
    objects = MemoryObjectStore()

    persist_outputs(state, store=store, objects=objects)
    doc = next(d for d in store.list_documents(project_id) if d.kind == "final_report")
    html = objects.get_bytes(doc.object_key).decode("utf-8")
    assert 'data-report-theme="neutral"' in html

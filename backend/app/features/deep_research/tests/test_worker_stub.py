"""Worker seam: stub research run status transitions + Document registration."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.orm import configure_mappers

from app.features.deep_research.storage.object_store import MemoryObjectStore
from app.features.deep_research.worker import (
    StubResearchStore,
    execute_stub_research_run,
)


def test_worker_module_registers_related_sqlalchemy_mappers() -> None:
    """Celery imports worker without FastAPI seed; User/Thread must still resolve."""
    configure_mappers()


def _seed_queued_run(store: StubResearchStore) -> UUID:
    user_id = uuid4()
    project_id = uuid4()
    brief_id = uuid4()
    run_id = uuid4()
    store.seed_run(
        run_id=run_id,
        project_id=project_id,
        user_id=user_id,
        brief_id=brief_id,
        status="queued",
    )
    return run_id


def test_stub_worker_transitions_queued_to_completed_and_registers_final_report() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id = _seed_queued_run(store)

    execute_stub_research_run(run_id, store=store, objects=objects)

    run = store.get_run(run_id)
    assert run is not None
    assert run.status == "completed"

    docs = store.list_documents(run.project_id)
    assert len(docs) == 1
    doc = docs[0]
    assert doc.kind == "final_report"
    assert doc.title
    assert doc.content_type == "text/html; charset=utf-8"
    assert doc.byte_size > 0
    assert doc.run_id == run_id
    assert doc.project_id == run.project_id
    assert objects.get_bytes(doc.object_key) is not None
    assert b"<html" in objects.get_bytes(doc.object_key).lower()


def test_stub_worker_is_idempotent_when_run_already_completed() -> None:
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id = _seed_queued_run(store)

    execute_stub_research_run(run_id, store=store, objects=objects)
    first_docs = store.list_documents(store.get_run(run_id).project_id)
    first_keys = list(objects.keys())

    execute_stub_research_run(run_id, store=store, objects=objects)

    assert store.get_run(run_id).status == "completed"
    assert store.list_documents(store.get_run(run_id).project_id) == first_docs
    assert list(objects.keys()) == first_keys


def test_stub_worker_passes_through_running_then_registers_while_completing() -> None:
    """Status machine visits running before terminal; document is registered."""
    store = StubResearchStore()
    objects = MemoryObjectStore()
    run_id = _seed_queued_run(store)

    execute_stub_research_run(run_id, store=store, objects=objects)

    assert store.status_history[run_id] == ["queued", "running", "completed"]
    assert any(d.kind == "final_report" for d in store.list_documents(store.get_run(run_id).project_id))

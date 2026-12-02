"""Celery research worker: Research graph invoke + Document publish."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Callable
from uuid import UUID, uuid4

from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import select
from sqlalchemy.orm import Session

# Related mappers must load with ResearchProject: Celery has no FastAPI seed import.
from app.features.chat.persistence.models import Message, Thread  # noqa: F401
from app.features.deep_research.document_keys import (
    DOCUMENT_KIND_FINAL,
    HTML_CONTENT_TYPE,
    run_object_key,
)
from app.features.deep_research.persistence.models import (
    ResearchBrief,
    ResearchDocument,
    ResearchProject,
    ResearchRun,
)
from app.features.deep_research.storage.object_store import (
    ObjectStore,
    build_object_store_from_settings,
)
from app.features.users.models import User  # noqa: F401
from app.shared.db.session import SyncSessionLocal

logger = logging.getLogger(__name__)

STUB_FINAL_TITLE = "Research report"
TERMINAL_STATUSES = frozenset({"completed", "failed", "timed_out"})
RUN_STATUS_QUEUED = "queued"
RUN_STATUS_RUNNING = "running"
RUN_STATUS_COMPLETED = "completed"
RUN_STATUS_FAILED = "failed"
RUN_STATUS_TIMED_OUT = "timed_out"

DeepResearchFn = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass
class DocumentRecord:
    id: UUID
    project_id: UUID
    run_id: UUID
    kind: str
    title: str
    object_key: str
    content_type: str
    byte_size: int
    created_at: datetime


@dataclass
class RunRecord:
    id: UUID
    project_id: UUID
    user_id: UUID
    brief_id: UUID
    status: str
    thread_id: str = ""
    report_theme: str = "neutral"
    brief_text: str = ""
    project_title: str = ""


@dataclass
class StubResearchStore:
    """In-memory unit of work for worker seam tests (no Postgres/MinIO)."""

    _runs: dict[UUID, RunRecord] = field(default_factory=dict)
    _documents: dict[UUID, DocumentRecord] = field(default_factory=dict)
    status_history: dict[UUID, list[str]] = field(default_factory=dict)

    def seed_run(
        self,
        *,
        run_id: UUID,
        project_id: UUID,
        user_id: UUID,
        brief_id: UUID,
        status: str,
        brief_content: str = "",
        report_theme: str = "neutral",
        project_title: str = "",
        thread_id: str = "",
    ) -> None:
        self._runs[run_id] = RunRecord(
            id=run_id,
            project_id=project_id,
            user_id=user_id,
            brief_id=brief_id,
            status=status,
            thread_id=thread_id or f"research-run-{run_id}",
            report_theme=report_theme,
            brief_text=brief_content,
            project_title=project_title,
        )
        self.status_history[run_id] = [status]

    def get_run(self, run_id: UUID) -> RunRecord | None:
        return self._runs.get(run_id)

    def set_run_status(self, run_id: UUID, status: str) -> None:
        run = self._runs[run_id]
        run.status = status
        self.status_history.setdefault(run_id, []).append(status)

    def register_document(
        self,
        *,
        project_id: UUID,
        run_id: UUID,
        kind: str,
        title: str,
        object_key: str,
        content_type: str,
        byte_size: int,
    ) -> DocumentRecord:
        doc = DocumentRecord(
            id=uuid4(),
            project_id=project_id,
            run_id=run_id,
            kind=kind,
            title=title,
            object_key=object_key,
            content_type=content_type,
            byte_size=byte_size,
            created_at=datetime.now(UTC),
        )
        self._documents[doc.id] = doc
        return doc

    def list_documents(self, project_id: UUID) -> list[DocumentRecord]:
        docs = [d for d in self._documents.values() if d.project_id == project_id]
        docs.sort(key=lambda d: d.created_at, reverse=True)
        return docs


@dataclass
class SqlAlchemyResearchStore:
    """Sync Postgres unit of work used by the Celery task body."""

    db: Session

    def get_run(self, run_id: UUID) -> RunRecord | None:
        row = self.db.scalar(select(ResearchRun).where(ResearchRun.id == run_id))
        if row is None:
            return None
        project = self.db.scalar(
            select(ResearchProject).where(ResearchProject.id == row.project_id)
        )
        if project is None:
            return None
        brief = self.db.scalar(
            select(ResearchBrief).where(ResearchBrief.id == row.brief_id)
        )
        brief_text = format_brief_text(brief.content if brief else {})
        theme = brief.report_theme if brief else "neutral"
        return RunRecord(
            id=row.id,
            project_id=row.project_id,
            user_id=project.user_id,
            brief_id=row.brief_id,
            status=row.status,
            thread_id=row.thread_id,
            report_theme=theme,
            brief_text=brief_text,
            project_title=project.title or "",
        )

    def set_run_status(self, run_id: UUID, status: str) -> None:
        row = self.db.scalar(select(ResearchRun).where(ResearchRun.id == run_id))
        if row is None:
            return
        row.status = status
        self.db.commit()

    def register_document(
        self,
        *,
        project_id: UUID,
        run_id: UUID,
        kind: str,
        title: str,
        object_key: str,
        content_type: str,
        byte_size: int,
    ) -> DocumentRecord:
        doc = ResearchDocument(
            project_id=project_id,
            run_id=run_id,
            kind=kind,
            title=title,
            object_key=object_key,
            content_type=content_type,
            byte_size=byte_size,
        )
        self.db.add(doc)
        self.db.commit()
        self.db.refresh(doc)
        return DocumentRecord(
            id=doc.id,
            project_id=doc.project_id,
            run_id=doc.run_id,
            kind=doc.kind,
            title=doc.title,
            object_key=doc.object_key,
            content_type=doc.content_type,
            byte_size=doc.byte_size,
            created_at=doc.created_at,
        )

    def list_documents(self, project_id: UUID) -> list[DocumentRecord]:
        rows = self.db.scalars(
            select(ResearchDocument)
            .where(ResearchDocument.project_id == project_id)
            .order_by(ResearchDocument.created_at.desc())
        ).all()
        return [
            DocumentRecord(
                id=r.id,
                project_id=r.project_id,
                run_id=r.run_id,
                kind=r.kind,
                title=r.title,
                object_key=r.object_key,
                content_type=r.content_type,
                byte_size=r.byte_size,
                created_at=r.created_at,
            )
            for r in rows
        ]


def format_brief_text(content: dict[str, Any] | str | None) -> str:
    """Turn Brief JSONB into a text handoff for the Research graph."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if not content:
        return ""
    # Prefer a compact readable dump the prepare node wraps in <research_brief>.
    try:
        return json.dumps(content, indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(content)


def stub_final_report_html(*, title: str = STUB_FINAL_TITLE) -> bytes:
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{title}</title></head>"
        f"<body><h1>{title}</h1>"
        "<p>Stub research report — full graph lands in a later issue.</p>"
        "</body></html>"
    ).encode("utf-8")


def execute_stub_research_run(
    run_id: UUID | str,
    *,
    store: StubResearchStore | SqlAlchemyResearchStore | None = None,
    objects: ObjectStore | None = None,
) -> None:
    """queued → running → publish final_report → completed (idempotent)."""
    rid = UUID(str(run_id))
    owns_session = store is None
    db: Session | None = None
    if store is None:
        db = SyncSessionLocal()
        store = SqlAlchemyResearchStore(db)
    if objects is None:
        objects = build_object_store_from_settings()

    try:
        run = store.get_run(rid)
        if run is None:
            return
        if run.status in TERMINAL_STATUSES:
            return

        if run.status == RUN_STATUS_QUEUED:
            store.set_run_status(rid, RUN_STATUS_RUNNING)
            run = store.get_run(rid)
            assert run is not None

        existing_final = next(
            (
                d
                for d in store.list_documents(run.project_id)
                if d.run_id == run.id and d.kind == DOCUMENT_KIND_FINAL
            ),
            None,
        )
        if existing_final is None:
            html = stub_final_report_html()
            object_key = run_object_key(
                run.user_id, run.project_id, run.id, "final_report.html"
            )
            objects.put_bytes(object_key, html, content_type=HTML_CONTENT_TYPE)
            store.register_document(
                project_id=run.project_id,
                run_id=run.id,
                kind=DOCUMENT_KIND_FINAL,
                title=STUB_FINAL_TITLE,
                object_key=object_key,
                content_type=HTML_CONTENT_TYPE,
                byte_size=len(html),
            )
        store.set_run_status(rid, RUN_STATUS_COMPLETED)
    finally:
        if owns_session and db is not None:
            db.close()


def execute_research_run(
    run_id: UUID | str,
    *,
    store: StubResearchStore | SqlAlchemyResearchStore | None = None,
    objects: ObjectStore | None = None,
    deep_research_fn: DeepResearchFn | None = None,
    checkpointer: Any | None = None,
) -> None:
    """queued → running → Research graph → completed | failed | timed_out."""
    rid = UUID(str(run_id))
    owns_session = store is None
    db: Session | None = None
    if store is None:
        db = SyncSessionLocal()
        store = SqlAlchemyResearchStore(db)
    if objects is None:
        objects = build_object_store_from_settings()

    try:
        run = store.get_run(rid)
        if run is None:
            return
        if run.status in TERMINAL_STATUSES:
            return

        if run.status == RUN_STATUS_QUEUED:
            store.set_run_status(rid, RUN_STATUS_RUNNING)
            run = store.get_run(rid)
            assert run is not None

        existing_final = next(
            (
                d
                for d in store.list_documents(run.project_id)
                if d.run_id == run.id and d.kind == DOCUMENT_KIND_FINAL
            ),
            None,
        )
        if existing_final is not None:
            store.set_run_status(rid, RUN_STATUS_COMPLETED)
            return

        try:
            deep_fn = deep_research_fn
            if deep_fn is None:
                deep_fn = _build_production_deep_node(run)

            initial_state = {
                "research_brief": run.brief_text,
                "messages": [],
                "findings": [],
                "errors": [],
                "report_theme": run.report_theme,
                "report_title": run.project_title or "Research report",
                "user_id": str(run.user_id),
                "project_id": str(run.project_id),
                "run_id": str(run.id),
                "project_label": run.project_title or str(run.project_id),
                "run_label": str(run.id),
                "brief_label": str(run.brief_id),
            }

            _invoke_research_graph(
                run=run,
                deep_fn=deep_fn,
                store=store,
                objects=objects,
                checkpointer=checkpointer,
                use_postgres_checkpointer=deep_research_fn is None
                and checkpointer is None,
                initial_state=initial_state,
            )
            store.set_run_status(rid, RUN_STATUS_COMPLETED)
        except SoftTimeLimitExceeded:
            logger.warning("Research run %s hit soft time limit", rid)
            store.set_run_status(rid, RUN_STATUS_TIMED_OUT)
        except Exception:
            logger.exception("Research run %s failed", rid)
            store.set_run_status(rid, RUN_STATUS_FAILED)
    finally:
        if owns_session and db is not None:
            db.close()


def _invoke_research_graph(
    *,
    run: RunRecord,
    deep_fn: DeepResearchFn,
    store: StubResearchStore | SqlAlchemyResearchStore,
    objects: ObjectStore,
    checkpointer: Any | None,
    use_postgres_checkpointer: bool,
    initial_state: dict[str, Any],
) -> None:
    from app.features.deep_research.agent.research.graph import build_research_graph

    def _run(cp: Any | None) -> None:
        graph = build_research_graph(
            deep_research_fn=deep_fn,
            store=store,
            objects=objects,
            checkpointer=cp,
        )
        if cp is not None and run.thread_id:
            graph.invoke(
                initial_state, {"configurable": {"thread_id": run.thread_id}}
            )
        else:
            graph.invoke(initial_state)

    if checkpointer is not None:
        _run(checkpointer)
        return

    if not use_postgres_checkpointer:
        _run(None)
        return

    from langgraph.checkpoint.postgres import PostgresSaver

    from app.shared.config import get_settings

    conn_string = _sync_checkpoint_conn_string(get_settings().database_url)
    with PostgresSaver.from_conn_string(conn_string) as saver:
        saver.setup()
        _run(saver)


def _sync_checkpoint_conn_string(database_url: str) -> str:
    """PostgresSaver expects a libpq-style URL, not SQLAlchemy dialect prefixes."""
    url = database_url
    for prefix in ("postgresql+psycopg://", "postgresql+asyncpg://"):
        if url.startswith(prefix):
            return "postgresql://" + url[len(prefix) :]
    return url


def _build_production_deep_node(run: RunRecord) -> DeepResearchFn:
    from langchain_openai import ChatOpenAI
    from pydantic import SecretStr

    from app.features.deep_research.agent.research.deep_agent import (
        build_deep_research_agent,
        make_deep_research_node,
    )
    from app.shared.config import get_settings

    settings = get_settings()
    if not settings.tavily_api_key:
        raise RuntimeError("TAVILY_API_KEY is required for research runs")

    # Pass an explicit client: Celery does not put Settings into os.environ, so
    # model strings like "openai:…" fail looking up OPENAI_API_KEY.
    model = ChatOpenAI(
        model=settings.openai_model,
        api_key=SecretStr(settings.openai_api_key),
    )
    agent = build_deep_research_agent(
        model=model,
        user_id=run.user_id,
        project_id=run.project_id,
        run_id=run.id,
        tavily_api_key=settings.tavily_api_key,
        minio_bucket=settings.minio_bucket,
        minio_endpoint=settings.minio_endpoint,
        minio_access_key=settings.minio_access_key,
        minio_secret_key=settings.minio_secret_key,
    )
    return make_deep_research_node(agent)

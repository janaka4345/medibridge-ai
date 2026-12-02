import os
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

os.environ.setdefault("OPENAI_API_KEY", "test-key")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://test:test@localhost:5432/test"
)

from app.features.deep_research.schemas import (
    AcceptResponse,
    BriefSummary,
    DocumentResponse,
    MessageResponse,
    ProjectResponse,
    ReviseBriefResponse,
    RunResponse,
    RunSummary,
    ScopingOutcome,
)
from app.features.deep_research.storage.object_store import MemoryObjectStore
from app.features.deep_research.streaming.ui_message_stream import (
    stream_scoping_response,
)
from app.main import create_app
from app.shared.auth.dependencies import AuthenticatedUser, get_current_user
from app.shared.db.dependencies import get_async_db
from app.shared.exceptions import AppError, ConflictError, NotFoundError

DEV_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
OTHER_USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")
ACTIVE_RUN_STATUSES = frozenset({"queued", "running"})
HTML_CONTENT_TYPE = "text/html; charset=utf-8"


class MemoryResearchStore:
    """In-memory Project + Messages + Brief + Run + Document store for HTTP tests."""

    def __init__(self) -> None:
        self._projects: dict[uuid.UUID, ProjectResponse] = {}
        self._owners: dict[uuid.UUID, uuid.UUID] = {}
        self._messages: dict[uuid.UUID, list[MessageResponse]] = {}
        self._briefs: dict[uuid.UUID, str] = {}
        self._runs: dict[uuid.UUID, RunResponse] = {}
        self._project_runs: dict[uuid.UUID, list[uuid.UUID]] = {}
        self._documents: dict[uuid.UUID, DocumentResponse] = {}
        self.objects = MemoryObjectStore()
        self.enqueued_run_ids: list[uuid.UUID] = []
        self.fail_next_stream = False
        self.scoping_mode: str = "clarification"
        self.last_scoping_messages: list[dict] | None = None

    async def create_project(
        self, _db: object, user_id: uuid.UUID, title: str | None = None
    ) -> ProjectResponse:
        from app.features.deep_research.persistence.repository import (
            DEFAULT_PROJECT_TITLE,
        )

        now = datetime.now(UTC)
        project_id = uuid.uuid4()
        resolved_title = (
            title.strip() if title and title.strip() else DEFAULT_PROJECT_TITLE
        )
        project = ProjectResponse(
            id=project_id,
            title=resolved_title,
            created_at=now,
            updated_at=now,
            current_final_document_id=None,
            current_brief=None,
            latest_run=None,
        )
        self._projects[project_id] = project
        self._owners[project_id] = user_id
        self._messages[project_id] = []
        self._project_runs[project_id] = []
        return project

    async def list_projects(self, _db: object, user_id: uuid.UUID) -> list:
        owned = [p for pid, p in self._projects.items() if self._owners[pid] == user_id]
        owned.sort(key=lambda p: p.updated_at, reverse=True)
        return [
            SimpleNamespace(
                id=p.id,
                title=p.title,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
            for p in owned
        ]

    async def get_project(
        self, _db: object, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> ProjectResponse:
        owner = self._owners.get(project_id)
        if owner is None or owner != user_id:
            raise NotFoundError("Project not found")
        project = self._projects[project_id]
        return project.model_copy(
            update={
                "current_final_document_id": self._current_final_document_id(
                    project_id
                )
            }
        )

    def _current_final_document_id(self, project_id: uuid.UUID) -> uuid.UUID | None:
        completed_runs = [
            self._runs[rid]
            for rid in self._project_runs.get(project_id, [])
            if self._runs[rid].status == "completed"
        ]
        if not completed_runs:
            return None
        latest = max(completed_runs, key=lambda r: r.created_at)
        finals = [
            d
            for d in self._documents.values()
            if d.project_id == project_id
            and d.run_id == latest.id
            and d.kind == "final_report"
        ]
        if not finals:
            return None
        return finals[0].id

    def add_run(self, project_id: uuid.UUID, *, status: str = "queued") -> uuid.UUID:
        from datetime import timedelta

        now = datetime.now(UTC)
        # Ensure later adds sort as newer even within the same second.
        existing = len(self._project_runs.get(project_id, []))
        created_at = now + timedelta(seconds=existing)
        run_id = uuid.uuid4()
        brief = self._projects[project_id].current_brief
        brief_id = brief.id if brief is not None else uuid.uuid4()
        run = RunResponse(
            id=run_id,
            project_id=project_id,
            brief_id=brief_id,
            status=status,
            thread_id=f"research-run-{run_id}",
            created_at=created_at,
            updated_at=created_at,
        )
        self._runs[run_id] = run
        self._project_runs.setdefault(project_id, []).append(run_id)
        project = self._projects[project_id]
        self._projects[project_id] = project.model_copy(
            update={
                "latest_run": RunSummary(id=run_id, status=status),
                "updated_at": now,
            }
        )
        return run_id

    def add_completed_run(self, project_id: uuid.UUID) -> uuid.UUID:
        return self.add_run(project_id, status="completed")

    def register_document(
        self,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        *,
        kind: str,
        title: str,
        html_bytes: bytes | None = None,
        created_offset_seconds: int = 0,
    ) -> uuid.UUID:
        payload = html_bytes or b"<!DOCTYPE html><html><body>doc</body></html>"
        doc_id = uuid.uuid4()
        object_key = (
            f"users/{self._owners[project_id]}/projects/{project_id}/"
            f"runs/{run_id}/{doc_id}.html"
        )
        self.objects.put_bytes(
            object_key, payload, content_type=HTML_CONTENT_TYPE
        )
        created_at = datetime.now(UTC)
        if created_offset_seconds:
            from datetime import timedelta

            created_at = created_at + timedelta(seconds=created_offset_seconds)
        doc = DocumentResponse(
            id=doc_id,
            project_id=project_id,
            run_id=run_id,
            kind=kind,
            title=title,
            object_key=object_key,
            content_type=HTML_CONTENT_TYPE,
            byte_size=len(payload),
            created_at=created_at,
        )
        self._documents[doc_id] = doc
        return doc_id

    def put_unregistered_object(self, key: str, data: bytes) -> None:
        self.objects.put_bytes(key, data, content_type="application/octet-stream")

    async def list_documents(
        self,
        _db: object,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        *,
        run_id: uuid.UUID | None = None,
    ) -> list[DocumentResponse]:
        self._require_owner(user_id, project_id)
        docs = [
            d
            for d in self._documents.values()
            if d.project_id == project_id and (run_id is None or d.run_id == run_id)
        ]
        docs.sort(key=lambda d: d.created_at, reverse=True)
        return docs

    async def get_document(
        self,
        _db: object,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> DocumentResponse:
        self._require_owner(user_id, project_id)
        doc = self._documents.get(document_id)
        if doc is None or doc.project_id != project_id:
            raise NotFoundError("Document not found")
        return doc

    async def get_document_content(
        self,
        _db: object,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> tuple[bytes, str]:
        doc = await self.get_document(_db, user_id, project_id, document_id)
        data = self.objects.get_bytes(doc.object_key)
        if data is None:
            raise NotFoundError("Document content not found")
        return data, doc.content_type

    def _require_owner(self, user_id: uuid.UUID, project_id: uuid.UUID) -> None:
        owner = self._owners.get(project_id)
        if owner is None or owner != user_id:
            raise NotFoundError("Project not found")

    def _has_active_run(self, project_id: uuid.UUID) -> bool:
        for run_id in self._project_runs.get(project_id, []):
            run = self._runs[run_id]
            if run.status in ACTIVE_RUN_STATUSES:
                return True
        return False

    async def require_writable_project(
        self, _db: object, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> None:
        self._require_owner(user_id, project_id)
        if self._has_active_run(project_id):
            raise ConflictError(
                "An active research run already exists for this project"
            )

    async def add_message(
        self, project_id: uuid.UUID, role: str, content: str
    ) -> MessageResponse:
        message = MessageResponse(
            id=uuid.uuid4(),
            role=role,
            content=content,
            created_at=datetime.now(UTC),
        )
        self._messages.setdefault(project_id, []).append(message)
        return message

    async def list_messages(
        self, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> list[MessageResponse]:
        self._require_owner(user_id, project_id)
        return list(self._messages.get(project_id, []))

    def set_pending_brief(self, project_id: uuid.UUID) -> uuid.UUID:
        project = self._projects[project_id]
        current = project.current_brief
        # Mirror repo: promote draft/pending in place; otherwise create a new brief.
        if current is not None and current.status in {
            "draft",
            "pending_verification",
        }:
            updated = BriefSummary(id=current.id, status="pending_verification")
            self._briefs[updated.id] = updated.status
            self._projects[project_id] = project.model_copy(
                update={"current_brief": updated, "updated_at": datetime.now(UTC)}
            )
            return updated.id

        brief = BriefSummary(id=uuid.uuid4(), status="pending_verification")
        self._briefs[brief.id] = brief.status
        self._projects[project_id] = project.model_copy(
            update={"current_brief": brief, "updated_at": datetime.now(UTC)}
        )
        return brief.id

    def brief_status(self, brief_id: uuid.UUID) -> str | None:
        return self._briefs.get(brief_id)

    async def revise_brief(
        self, _db: object, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> ReviseBriefResponse:
        self._require_owner(user_id, project_id)
        if self._has_active_run(project_id):
            raise ConflictError(
                "An active research run already exists for this project"
            )
        project = self._projects[project_id]
        prior = project.current_brief
        if prior is None:
            raise AppError("No current brief to revise")

        self._briefs[prior.id] = "superseded"
        draft = BriefSummary(id=uuid.uuid4(), status="draft")
        self._briefs[draft.id] = draft.status
        self._projects[project_id] = project.model_copy(
            update={"current_brief": draft, "updated_at": datetime.now(UTC)}
        )
        return ReviseBriefResponse(brief_id=draft.id)

    def _set_pending_brief(
        self,
        project_id: uuid.UUID,
        *,
        content: dict[str, Any],
        report_theme: str,
    ) -> BriefSummary:
        brief_id = self.set_pending_brief(project_id)
        project = self._projects[project_id]
        assert project.current_brief is not None
        return project.current_brief

    async def accept_brief(
        self, _db: object, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> AcceptResponse:
        self._require_owner(user_id, project_id)
        if self._has_active_run(project_id):
            raise ConflictError(
                "An active research run already exists for this project"
            )
        project = self._projects[project_id]
        brief = project.current_brief
        if brief is None or brief.status != "pending_verification":
            raise AppError("Current brief must be pending_verification")

        now = datetime.now(UTC)
        run_id = uuid.uuid4()
        accepted = BriefSummary(id=brief.id, status="accepted")
        self._briefs[brief.id] = "accepted"
        run = RunResponse(
            id=run_id,
            project_id=project_id,
            brief_id=brief.id,
            status="queued",
            thread_id=f"research-run-{run_id}",
            created_at=now,
            updated_at=now,
        )
        self._runs[run_id] = run
        self._project_runs.setdefault(project_id, []).append(run_id)
        self._projects[project_id] = project.model_copy(
            update={
                "current_brief": accepted,
                "latest_run": RunSummary(id=run_id, status="queued"),
                "updated_at": now,
            }
        )
        self.enqueued_run_ids.append(run_id)
        return AcceptResponse(run_id=run_id)

    async def get_run(
        self,
        _db: object,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> RunResponse:
        self._require_owner(user_id, project_id)
        run = self._runs.get(run_id)
        if run is None or run.project_id != project_id:
            raise NotFoundError("Run not found")
        return run

    def set_run_status(self, run_id: uuid.UUID, status: str) -> None:
        run = self._runs[run_id]
        updated = run.model_copy(
            update={"status": status, "updated_at": datetime.now(UTC)}
        )
        self._runs[run_id] = updated
        project = self._projects[run.project_id]
        latest = project.latest_run
        if latest is not None and latest.id == run_id:
            self._projects[run.project_id] = project.model_copy(
                update={
                    "latest_run": RunSummary(id=run_id, status=status),
                    "updated_at": datetime.now(UTC),
                }
            )

    async def stream_clarify(
        self, user_id: uuid.UUID, project_id: uuid.UUID, request_messages: list
    ) -> AsyncIterator[str]:
        from app.features.deep_research.streaming.message_parsing import (
            extract_latest_user_text,
        )

        self._require_owner(user_id, project_id)
        if self._has_active_run(project_id):
            raise ConflictError(
                "An active research run already exists for this project"
            )
        user_text = extract_latest_user_text(request_messages)
        if not user_text:
            raise AppError("No user message provided")

        await self.add_message(project_id, role="user", content=user_text)
        db_messages = await self.list_messages(user_id, project_id)
        self.last_scoping_messages = [
            {"role": m.role, "content": m.content} for m in db_messages
        ]

        if self.scoping_mode == "verification":
            assistant_text = (
                "We will compare EV battery chemistries for EU passenger cars "
                "2020–2025 for product managers."
            )
            outcome_kind = "verification"
        else:
            assistant_text = (
                "Which geography and time range should this research cover?"
            )
            outcome_kind = "clarification"

        async def text_chunks() -> AsyncIterator[str]:
            if self.fail_next_stream:
                self.fail_next_stream = False
                yield "partial"
                raise RuntimeError("scoping failed")
            yield assistant_text

        async def on_complete(full_text: str) -> ScopingOutcome | None:
            await self.add_message(project_id, role="assistant", content=full_text)
            if outcome_kind == "verification":
                brief = self._set_pending_brief(
                    project_id,
                    content={"objective": full_text},
                    report_theme="technical",
                )
                return ScopingOutcome(kind="verification", brief_id=brief.id)
            return None

        async for event in stream_scoping_response(
            text_chunks(),
            outcome=ScopingOutcome(kind=outcome_kind, brief_id=None),
            on_complete=on_complete,
        ):
            yield event


@pytest.fixture
def research_store() -> MemoryResearchStore:
    return MemoryResearchStore()


@pytest.fixture
def project_store(research_store: MemoryResearchStore) -> MemoryResearchStore:
    """Alias kept for issue-11 project CRUD tests."""
    return research_store


@pytest.fixture
def app(research_store: MemoryResearchStore, monkeypatch):
    import app.features.deep_research.service as research_service

    monkeypatch.setattr(
        research_service, "create_project", research_store.create_project
    )
    monkeypatch.setattr(research_service, "list_projects", research_store.list_projects)
    monkeypatch.setattr(research_service, "get_project", research_store.get_project)
    monkeypatch.setattr(research_service, "list_messages", research_store.list_messages)
    monkeypatch.setattr(
        research_service, "stream_clarify", research_store.stream_clarify
    )
    monkeypatch.setattr(
        research_service,
        "require_writable_project",
        research_store.require_writable_project,
    )
    monkeypatch.setattr(research_service, "accept_brief", research_store.accept_brief)
    monkeypatch.setattr(research_service, "revise_brief", research_store.revise_brief)
    monkeypatch.setattr(research_service, "get_run", research_store.get_run)
    monkeypatch.setattr(
        research_service, "list_documents", research_store.list_documents
    )
    monkeypatch.setattr(research_service, "get_document", research_store.get_document)
    monkeypatch.setattr(
        research_service,
        "get_document_content",
        research_store.get_document_content,
    )
    research_service.set_object_store(research_store.objects)

    class _FakeSyncSession:
        def close(self) -> None:
            return None

    monkeypatch.setattr("app.main.SyncSessionLocal", lambda: _FakeSyncSession())
    monkeypatch.setattr("app.main.ensure_dev_user", lambda _db: None)

    application = create_app()

    async def override_user() -> AuthenticatedUser:
        return AuthenticatedUser(id=DEV_USER_ID, display_name="Dev User")

    async def override_db() -> AsyncGenerator[AsyncSession, None]:
        from unittest.mock import AsyncMock

        yield AsyncMock(spec=AsyncSession)

    application.dependency_overrides[get_current_user] = override_user
    application.dependency_overrides[get_async_db] = override_db
    return application


@pytest.fixture
async def client(app) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

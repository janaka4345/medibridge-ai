from collections.abc import AsyncIterator
import asyncio
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.features.deep_research.agent.scoping.runtime import run_scoping_turn
from app.features.deep_research.persistence.models import (
    ResearchBrief,
    ResearchDocument,
    ResearchProject,
    ResearchRun,
)
from app.features.deep_research.persistence.repository import ProjectRepository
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
    UIMessage,
)
from app.features.deep_research.storage.object_store import (
    ObjectStore,
    build_object_store_from_settings,
)
from app.features.deep_research.streaming.message_parsing import (
    extract_latest_user_text,
)
from app.features.deep_research.streaming.ui_message_stream import (
    stream_scoping_response,
)
from app.features.deep_research.tasks import enqueue_research_run
from app.shared.db.session import AsyncSessionLocal
from app.shared.exceptions import AppError, NotFoundError

_object_store: ObjectStore | None = None


def get_object_store() -> ObjectStore:
    global _object_store
    if _object_store is None:
        _object_store = build_object_store_from_settings()
    return _object_store


def set_object_store(store: ObjectStore | None) -> None:
    """Test seam for injecting a memory object store."""
    global _object_store
    _object_store = store


def _brief_summary(brief: ResearchBrief | None) -> BriefSummary | None:
    if brief is None:
        return None
    return BriefSummary(id=brief.id, status=brief.status)


def _run_summary(run: ResearchRun | None) -> RunSummary | None:
    if run is None:
        return None
    return RunSummary(id=run.id, status=run.status)


def to_project_response(
    project: ResearchProject,
    *,
    current_brief: ResearchBrief | None = None,
    latest_run: ResearchRun | None = None,
    current_final_document_id: UUID | None = None,
) -> ProjectResponse:
    """Map a project row to the GET detail shape."""
    return ProjectResponse(
        id=project.id,
        title=project.title,
        created_at=project.created_at,
        updated_at=project.updated_at,
        current_final_document_id=current_final_document_id,
        current_brief=_brief_summary(current_brief),
        latest_run=_run_summary(latest_run),
    )


async def create_project(
    db: AsyncSession, user_id: UUID, title: str | None = None
) -> ProjectResponse:
    repo = ProjectRepository(db)
    project = await repo.create_project(user_id, title=title)
    return to_project_response(project)


async def list_projects(db: AsyncSession, user_id: UUID) -> list[ResearchProject]:
    repo = ProjectRepository(db)
    return await repo.list_projects(user_id)


async def get_project(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> ProjectResponse:
    repo = ProjectRepository(db)
    project = await repo.get_project_for_user(user_id, project_id)
    brief = None
    if project.current_brief_id is not None:
        brief = await repo.get_brief(project.current_brief_id)
    latest_run = await repo.get_latest_run(project_id)
    current_final = await repo.get_current_final_document_id(project_id)
    return to_project_response(
        project,
        current_brief=brief,
        latest_run=latest_run,
        current_final_document_id=current_final,
    )


async def list_messages(user_id: UUID, project_id: UUID) -> list[MessageResponse]:
    async with AsyncSessionLocal() as db:
        repo = ProjectRepository(db)
        await repo.get_project_for_user(user_id, project_id)
        messages = await repo.list_messages(project_id)
        return [MessageResponse.model_validate(m) for m in messages]


async def require_writable_project(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> None:
    """Pre-SSE ownership + active-run check.

    Must not take ``FOR UPDATE`` here: the Depends session stays open for the
    whole StreamingResponse, and ``stream_clarify`` locks the same Project on
    a second session — a held preflight lock deadlocks the SSE body.
    """
    repo = ProjectRepository(db)
    await repo.get_project_for_user(user_id, project_id)
    await repo.assert_no_active_run(project_id)


async def accept_brief(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> AcceptResponse:
    repo = ProjectRepository(db)
    run = await repo.accept_brief_and_create_run(user_id, project_id)
    enqueue_research_run(run.id)
    return AcceptResponse(run_id=run.id)


async def revise_brief(
    db: AsyncSession, user_id: UUID, project_id: UUID
) -> ReviseBriefResponse:
    repo = ProjectRepository(db)
    brief = await repo.revise_brief(user_id, project_id)
    return ReviseBriefResponse(brief_id=brief.id)


async def get_run(
    db: AsyncSession, user_id: UUID, project_id: UUID, run_id: UUID
) -> RunResponse:
    repo = ProjectRepository(db)
    run = await repo.get_run_for_user(user_id, project_id, run_id)
    return RunResponse.model_validate(run)


async def list_documents(
    db: AsyncSession,
    user_id: UUID,
    project_id: UUID,
    *,
    run_id: UUID | None = None,
) -> list[DocumentResponse]:
    repo = ProjectRepository(db)
    await repo.get_project_for_user(user_id, project_id)
    docs = await repo.list_documents(project_id, run_id=run_id)
    return [DocumentResponse.model_validate(d) for d in docs]


async def get_document(
    db: AsyncSession, user_id: UUID, project_id: UUID, document_id: UUID
) -> DocumentResponse:
    repo = ProjectRepository(db)
    doc = await repo.get_document_for_user(user_id, project_id, document_id)
    return DocumentResponse.model_validate(doc)


async def get_document_content(
    db: AsyncSession, user_id: UUID, project_id: UUID, document_id: UUID
) -> tuple[bytes, str]:
    repo = ProjectRepository(db)
    doc: ResearchDocument = await repo.get_document_for_user(
        user_id, project_id, document_id
    )
    data = get_object_store().get_bytes(doc.object_key)
    if data is None:
        raise NotFoundError("Document content not found")
    return data, doc.content_type


def require_user_text(request_messages: list[UIMessage]) -> str:
    user_text = extract_latest_user_text(request_messages)
    if not user_text:
        raise AppError("No user message provided")
    return user_text


async def stream_clarify(
    user_id: UUID,
    project_id: UUID,
    request_messages: list[UIMessage],
) -> AsyncIterator[str]:
    user_text = require_user_text(request_messages)

    async def generate() -> AsyncIterator[str]:
        async with AsyncSessionLocal() as db:
            repo = ProjectRepository(db)
            project = await repo.get_project_for_update(user_id, project_id)
            await repo.assert_no_active_run(project_id)
            await repo.add_message(project_id, role="user", content=user_text)
            # add_message commits and releases FOR UPDATE before the LLM runs.

            db_messages = await repo.list_messages(project_id)
            conversation = [{"role": m.role, "content": m.content} for m in db_messages]
            turn: dict = {}

            async def text_chunks() -> AsyncIterator[str]:
                # Sync LangGraph/LLM runs after SSE start/text-start are yielded.
                result = await asyncio.to_thread(run_scoping_turn, conversation)
                assistant_text = (result.get("assistant_text") or "").strip()
                if not assistant_text:
                    raise AppError("Scoping produced no assistant text")
                outcome_kind = result.get("scoping_outcome") or "clarification"
                if outcome_kind not in ("clarification", "verification"):
                    outcome_kind = "clarification"
                turn["outcome_kind"] = outcome_kind
                turn["brief_payload"] = result.get("research_brief")
                turn["report_theme"] = result.get("report_theme") or "neutral"
                yield assistant_text

            async def on_complete(full_text: str) -> ScopingOutcome | None:
                outcome_kind = turn.get("outcome_kind") or "clarification"
                if outcome_kind == "verification":
                    brief_payload = turn.get("brief_payload")
                    if not isinstance(brief_payload, dict):
                        raise AppError("Verification requires a research brief")
                    brief = await repo.complete_verification_turn(
                        project,
                        assistant_text=full_text,
                        content=brief_payload,
                        report_theme=turn.get("report_theme") or "neutral",
                    )
                    return ScopingOutcome(kind="verification", brief_id=brief.id)

                await repo.add_message(project_id, role="assistant", content=full_text)
                return None

            async for event in stream_scoping_response(
                text_chunks(),
                outcome=ScopingOutcome(kind="clarification", brief_id=None),
                on_complete=on_complete,
            ):
                yield event

    async for event in generate():
        yield event

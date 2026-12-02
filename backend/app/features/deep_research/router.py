from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.deep_research import service
from app.features.deep_research.schemas import (
    AcceptResponse,
    ClarifyRequest,
    DocumentResponse,
    MessageResponse,
    ProjectCreateRequest,
    ProjectListItem,
    ProjectResponse,
    ReviseBriefResponse,
    RunResponse,
)
from app.features.deep_research.streaming.ui_message_stream import STREAM_HEADERS
from app.shared.auth.dependencies import AuthenticatedUser, get_current_user
from app.shared.db.dependencies import get_async_db

router = APIRouter(prefix="/api/v1/research/projects", tags=["research-projects"])


def _byte_chunks(data: bytes, chunk_size: int = 64 * 1024):
    for offset in range(0, len(data), chunk_size):
        yield data[offset : offset + chunk_size]


@router.get("", response_model=list[ProjectListItem])
async def list_projects(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> list[ProjectListItem]:
    projects = await service.list_projects(db, current_user.id)
    return [ProjectListItem.model_validate(p) for p in projects]


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    body: ProjectCreateRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> ProjectResponse:
    payload = body or ProjectCreateRequest()
    return await service.create_project(db, current_user.id, title=payload.title)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> ProjectResponse:
    return await service.get_project(db, current_user.id, project_id)


@router.get("/{project_id}/messages", response_model=list[MessageResponse])
async def list_messages(
    project_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[MessageResponse]:
    return await service.list_messages(current_user.id, project_id)


@router.post("/{project_id}/accept", response_model=AcceptResponse)
async def accept_brief(
    project_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> AcceptResponse:
    return await service.accept_brief(db, current_user.id, project_id)


@router.post("/{project_id}/revise-brief", response_model=ReviseBriefResponse)
async def revise_brief(
    project_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> ReviseBriefResponse:
    return await service.revise_brief(db, current_user.id, project_id)


@router.get("/{project_id}/runs/{run_id}", response_model=RunResponse)
async def get_run(
    project_id: UUID,
    run_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> RunResponse:
    return await service.get_run(db, current_user.id, project_id, run_id)


@router.get("/{project_id}/documents", response_model=list[DocumentResponse])
async def list_documents(
    project_id: UUID,
    run_id: UUID | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> list[DocumentResponse]:
    return await service.list_documents(db, current_user.id, project_id, run_id=run_id)


@router.get(
    "/{project_id}/documents/{document_id}",
    response_model=DocumentResponse,
)
async def get_document(
    project_id: UUID,
    document_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> DocumentResponse:
    return await service.get_document(db, current_user.id, project_id, document_id)


@router.get("/{project_id}/documents/{document_id}/content")
async def get_document_content(
    project_id: UUID,
    document_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> StreamingResponse:
    data, content_type = await service.get_document_content(
        db, current_user.id, project_id, document_id
    )
    return StreamingResponse(
        _byte_chunks(data),
        media_type=content_type,
    )


@router.post("/{project_id}/chat")
async def clarify_chat(
    project_id: UUID,
    body: ClarifyRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_db),
) -> StreamingResponse:
    # Ownership + active-run + empty-body checks must run before SSE headers.
    await service.require_writable_project(db, current_user.id, project_id)
    service.require_user_text(body.messages)
    stream = service.stream_clarify(current_user.id, project_id, body.messages)
    return StreamingResponse(
        stream, media_type="text/event-stream", headers=STREAM_HEADERS
    )

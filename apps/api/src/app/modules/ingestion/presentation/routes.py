import hmac
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.interface import IdentityUser, Role, require_roles
from app.modules.ingestion.application.ports import CrawlDispatcher
from app.modules.ingestion.domain.errors import (
    CrawlRunNotFoundError,
    DataSourceNotApprovedError,
    DataSourceNotFoundError,
    DuplicateDataSourceError,
    IngestionDomainError,
    InvalidIngestionStateError,
    StagedChangeNotFoundError,
)
from app.modules.ingestion.domain.models import (
    CrawlMode,
    CrawlRun,
    CrawlRunStatus,
    DataSource,
    LegalClearanceStatus,
    ReconcileResult,
    StagedChange,
    StagedChangeReviewStatus,
    StagedEntityType,
)
from app.modules.ingestion.infrastructure.dispatcher import RedisCeleryCrawlDispatcher
from app.modules.ingestion.infrastructure.reconciler import IngestionReconciler
from app.modules.ingestion.infrastructure.repository import IngestionRepository
from app.modules.ingestion.infrastructure.review_service import StagedChangeReviewService
from app.modules.ingestion.presentation.catalog_gateway import CatalogInterfaceGateway
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_db
from app.shared.exceptions import AppError, ConflictError, NotFoundError, UnauthorizedError

admin_router = APIRouter(prefix="/api/ingestion/admin", tags=["ingestion-admin"])
internal_router = APIRouter(prefix="/internal/ingestion", tags=["ingestion-internal"])


def _translate_ingestion_error(exc: IngestionDomainError) -> AppError:
    if isinstance(exc, (DataSourceNotFoundError, CrawlRunNotFoundError, StagedChangeNotFoundError)):
        return NotFoundError(str(exc))
    if isinstance(exc, DuplicateDataSourceError):
        return ConflictError(str(exc))
    if isinstance(exc, (DataSourceNotApprovedError, InvalidIngestionStateError)):
        return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)
    return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)


def get_ingestion_repository(
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> IngestionRepository:
    return IngestionRepository(db)


def get_crawl_dispatcher(
    settings: Annotated[Settings, Depends(get_settings)],
) -> CrawlDispatcher:
    return RedisCeleryCrawlDispatcher(settings.redis_url)


def require_internal_api_token(
    settings: Annotated[Settings, Depends(get_settings)],
    x_internal_token: Annotated[str | None, Header(alias="X-Internal-Token")] = None,
) -> None:
    expected = settings.internal_api_token
    if not expected or not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        raise UnauthorizedError("Invalid or missing internal API token")


# ------------------------------------------------------------------
# Schemas (camelCase JSON)
# ------------------------------------------------------------------


class DataSourceResponse(BaseModel):
    id: UUID
    code: str
    name: str
    spiderName: str
    entityType: StagedEntityType
    baseUrl: str
    legalClearanceStatus: LegalClearanceStatus
    legalClearanceNotes: str | None
    isEnabled: bool
    robotsObey: bool
    crawlDelaySec: float
    crawlMode: CrawlMode
    crawlConfig: dict[str, Any]
    createdAt: datetime
    updatedAt: datetime


class CreateDataSourceRequest(BaseModel):
    code: str = Field(min_length=2, max_length=64)
    name: str = Field(min_length=2, max_length=160)
    spiderName: str = Field(min_length=2, max_length=64)
    entityType: StagedEntityType
    baseUrl: str = Field(min_length=1)
    legalClearanceStatus: LegalClearanceStatus = LegalClearanceStatus.PENDING_REVIEW
    legalClearanceNotes: str | None = None
    isEnabled: bool = False
    robotsObey: bool = False
    crawlDelaySec: float = Field(default=2.0, ge=2.0)
    crawlMode: CrawlMode = CrawlMode.FIXTURE
    crawlConfig: dict[str, Any] = Field(default_factory=dict)


class UpdateDataSourceRequest(BaseModel):
    name: str | None = None
    spiderName: str | None = None
    baseUrl: str | None = None
    legalClearanceStatus: LegalClearanceStatus | None = None
    legalClearanceNotes: str | None = None
    isEnabled: bool | None = None
    robotsObey: bool | None = None
    crawlDelaySec: float | None = Field(default=None, ge=2.0)
    crawlMode: CrawlMode | None = None
    crawlConfig: dict[str, Any] | None = None


class TriggerCrawlRunRequest(BaseModel):
    crawlMode: CrawlMode | None = None


class CrawlRunResponse(BaseModel):
    id: UUID
    sourceId: UUID
    status: CrawlRunStatus
    crawlMode: CrawlMode
    triggeredByUserId: UUID | None
    celeryTaskId: str | None
    itemsScraped: int
    itemsInvalid: int
    itemsSkippedNonDoctor: int
    itemsSuppressedOptOut: int
    itemsUnchangedHeartbeat: int
    stagedChangesCreated: int
    errorSummary: str | None
    telemetry: dict[str, Any]
    startedAt: datetime | None
    finishedAt: datetime | None
    createdAt: datetime
    updatedAt: datetime


class DuplicateCandidateResponse(BaseModel):
    doctorId: UUID
    canonicalName: str
    similarity: float


class StagedChangeResponse(BaseModel):
    id: UUID
    crawlRunId: UUID
    stagedItemId: UUID
    sourceId: UUID
    entityType: StagedEntityType
    externalSourceKey: str
    changeType: str
    matchedEntityId: UUID | None
    matchMethod: str | None
    duplicateCandidateIds: list[UUID]
    duplicateCandidates: list[DuplicateCandidateResponse]
    proposedPayload: dict[str, Any]
    diffFields: dict[str, dict[str, Any]]
    resolvedSpecialtyCodes: list[str]
    unmappedSpecialtyLabels: list[str]
    reviewStatus: StagedChangeReviewStatus
    reviewedByUserId: UUID | None
    reviewedAt: datetime | None
    reviewReason: str | None
    appliedEntityId: UUID | None
    createdAt: datetime
    updatedAt: datetime


class ReconcileResponse(BaseModel):
    crawlRunId: UUID
    status: CrawlRunStatus
    itemsProcessed: int
    itemsSuppressedOptOut: int
    itemsUnchangedHeartbeat: int
    stagedChangesCreated: int
    unmappedSpecialtyCount: int


class NewSpecialtyAliasInput(BaseModel):
    alias: str = Field(min_length=1, max_length=160)
    specialtyCode: str = Field(min_length=1, max_length=64)


class ApproveStagedChangeRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=500)
    specialtyCodesOverride: list[str] | None = None
    newSpecialtyAliases: list[NewSpecialtyAliasInput] = Field(default_factory=list)


class MergeStagedChangeRequest(BaseModel):
    targetDoctorId: UUID
    reason: str = Field(min_length=2, max_length=500)
    newSpecialtyAliases: list[NewSpecialtyAliasInput] = Field(default_factory=list)


class RejectStagedChangeRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


def _serialize_data_source(src: DataSource) -> DataSourceResponse:
    return DataSourceResponse(
        id=src.id,
        code=src.code,
        name=src.name,
        spiderName=src.spider_name,
        entityType=src.entity_type,
        baseUrl=src.base_url,
        legalClearanceStatus=src.legal_clearance_status,
        legalClearanceNotes=src.legal_clearance_notes,
        isEnabled=src.is_enabled,
        robotsObey=src.robots_obey,
        crawlDelaySec=src.crawl_delay_sec,
        crawlMode=src.crawl_mode,
        crawlConfig=src.crawl_config,
        createdAt=src.created_at,
        updatedAt=src.updated_at,
    )


def _serialize_crawl_run(run: CrawlRun) -> CrawlRunResponse:
    return CrawlRunResponse(
        id=run.id,
        sourceId=run.source_id,
        status=run.status,
        crawlMode=run.crawl_mode,
        triggeredByUserId=run.triggered_by_user_id,
        celeryTaskId=run.celery_task_id,
        itemsScraped=run.items_scraped,
        itemsInvalid=run.items_invalid,
        itemsSkippedNonDoctor=run.items_skipped_non_doctor,
        itemsSuppressedOptOut=run.items_suppressed_opt_out,
        itemsUnchangedHeartbeat=run.items_unchanged_heartbeat,
        stagedChangesCreated=run.staged_changes_created,
        errorSummary=run.error_summary,
        telemetry=run.telemetry,
        startedAt=run.started_at,
        finishedAt=run.finished_at,
        createdAt=run.created_at,
        updatedAt=run.updated_at,
    )


def _serialize_staged_change(change: StagedChange) -> StagedChangeResponse:
    return StagedChangeResponse(
        id=change.id,
        crawlRunId=change.crawl_run_id,
        stagedItemId=change.staged_item_id,
        sourceId=change.source_id,
        entityType=change.entity_type,
        externalSourceKey=change.external_source_key,
        changeType=change.change_type.value,
        matchedEntityId=change.matched_entity_id,
        matchMethod=change.match_method,
        duplicateCandidateIds=list(change.duplicate_candidate_ids),
        duplicateCandidates=[
            DuplicateCandidateResponse(
                doctorId=c.doctor_id,
                canonicalName=c.canonical_name,
                similarity=c.similarity,
            )
            for c in change.duplicate_candidates
        ],
        proposedPayload=change.proposed_payload,
        diffFields=change.diff_fields,
        resolvedSpecialtyCodes=list(change.resolved_specialty_codes),
        unmappedSpecialtyLabels=list(change.unmapped_specialty_labels),
        reviewStatus=change.review_status,
        reviewedByUserId=change.reviewed_by_user_id,
        reviewedAt=change.reviewed_at,
        reviewReason=change.review_reason,
        appliedEntityId=change.applied_entity_id,
        createdAt=change.created_at,
        updatedAt=change.updated_at,
    )


def _serialize_reconcile(result: ReconcileResult) -> ReconcileResponse:
    return ReconcileResponse(
        crawlRunId=result.crawl_run_id,
        status=result.status,
        itemsProcessed=result.items_processed,
        itemsSuppressedOptOut=result.items_suppressed_opt_out,
        itemsUnchangedHeartbeat=result.items_unchanged_heartbeat,
        stagedChangesCreated=result.staged_changes_created,
        unmappedSpecialtyCount=result.unmapped_specialty_count,
    )


# ------------------------------------------------------------------
# Internal Phase-2 Reconcile Endpoint
# ------------------------------------------------------------------


@internal_router.post(
    "/crawl-runs/{crawl_run_id}/reconcile",
    response_model=ReconcileResponse,
    dependencies=[Depends(require_internal_api_token)],
)
async def reconcile_crawl_run_endpoint(
    crawl_run_id: UUID,
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> ReconcileResponse:
    try:
        result = await IngestionReconciler(db, CatalogInterfaceGateway(db)).reconcile_crawl_run(
            crawl_run_id
        )
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_reconcile(result)


# ------------------------------------------------------------------
# Catalog Administrator Endpoints
# ------------------------------------------------------------------


@admin_router.get("/data-sources", response_model=list[DataSourceResponse])
async def list_data_sources(
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
) -> list[DataSourceResponse]:
    return [_serialize_data_source(src) for src in await repo.list_data_sources()]


@admin_router.post(
    "/data-sources",
    response_model=DataSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_data_source(
    body: CreateDataSourceRequest,
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
) -> DataSourceResponse:
    try:
        src = await repo.create_data_source(
            code=body.code,
            name=body.name,
            spider_name=body.spiderName,
            entity_type=body.entityType,
            base_url=body.baseUrl,
            legal_clearance_status=body.legalClearanceStatus,
            legal_clearance_notes=body.legalClearanceNotes,
            is_enabled=body.isEnabled,
            robots_obey=body.robotsObey,
            crawl_delay_sec=body.crawlDelaySec,
            crawl_mode=body.crawlMode,
            crawl_config=body.crawlConfig,
        )
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_data_source(src)


@admin_router.patch("/data-sources/{source_id}", response_model=DataSourceResponse)
async def update_data_source(
    source_id: UUID,
    body: UpdateDataSourceRequest,
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
) -> DataSourceResponse:
    updates: dict[str, Any] = {
        "name": body.name,
        "spider_name": body.spiderName,
        "base_url": body.baseUrl,
        "legal_clearance_status": body.legalClearanceStatus,
        "legal_clearance_notes": body.legalClearanceNotes,
        "is_enabled": body.isEnabled,
        "robots_obey": body.robotsObey,
        "crawl_delay_sec": body.crawlDelaySec,
        "crawl_mode": body.crawlMode,
        "crawl_config": body.crawlConfig,
    }
    try:
        src = await repo.update_data_source(source_id, updates=updates)
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_data_source(src)


@admin_router.get("/crawl-runs", response_model=list[CrawlRunResponse])
async def list_crawl_runs(
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
    source_id: Annotated[UUID | None, Query()] = None,
    run_status: Annotated[CrawlRunStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[CrawlRunResponse]:
    runs = await repo.list_crawl_runs(source_id=source_id, status=run_status, limit=limit)
    return [_serialize_crawl_run(r) for r in runs]


@admin_router.post(
    "/data-sources/{source_id}/crawl-runs",
    response_model=CrawlRunResponse,
    status_code=status.HTTP_201_CREATED,
)
async def trigger_crawl_run(
    source_id: UUID,
    body: TriggerCrawlRunRequest,
    admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
    dispatcher: Annotated[CrawlDispatcher, Depends(get_crawl_dispatcher)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CrawlRunResponse:
    source = await repo.get_data_source_by_id(source_id)
    if source is None:
        raise NotFoundError(f"DataSource '{source_id}' not found")
    if source.legal_clearance_status != LegalClearanceStatus.APPROVED:
        raise _translate_ingestion_error(
            DataSourceNotApprovedError(
                f"DataSource '{source.code}' has legal_clearance_status="
                f"'{source.legal_clearance_status.value}'; "
                "only 'approved' sources can be dispatched"
            )
        )
    if not source.is_enabled:
        raise _translate_ingestion_error(
            InvalidIngestionStateError(f"DataSource '{source.code}' is disabled")
        )

    effective_mode = body.crawlMode or source.crawl_mode
    if effective_mode == CrawlMode.FIXTURE and settings.app_env not in ("local", "dev", "test"):
        raise _translate_ingestion_error(
            InvalidIngestionStateError(
                f"Fixture crawl mode is forbidden in app_env='{settings.app_env}'"
            )
        )

    run = await repo.create_crawl_run(
        source_id=source.id,
        crawl_mode=effective_mode,
        triggered_by_user_id=admin.id,
    )
    task_id = await dispatcher.dispatch_crawl_run(run.id)
    run = await repo.set_crawl_run_task_id(run.id, task_id)
    return _serialize_crawl_run(run)


@admin_router.get("/staged-changes", response_model=list[StagedChangeResponse])
async def list_staged_changes(
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
    review_status: Annotated[StagedChangeReviewStatus | None, Query()] = None,
    crawl_run_id: Annotated[UUID | None, Query()] = None,
    source_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[StagedChangeResponse]:
    changes = await repo.list_staged_changes(
        review_status=review_status,
        crawl_run_id=crawl_run_id,
        source_id=source_id,
        limit=limit,
    )
    return [_serialize_staged_change(c) for c in changes]


@admin_router.get("/staged-changes/{change_id}", response_model=StagedChangeResponse)
async def get_staged_change(
    change_id: UUID,
    _admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    repo: Annotated[IngestionRepository, Depends(get_ingestion_repository)],
) -> StagedChangeResponse:
    change = await repo.get_staged_change_by_id(change_id)
    if change is None:
        raise NotFoundError(f"StagedChange '{change_id}' not found")
    return _serialize_staged_change(change)


@admin_router.post("/staged-changes/{change_id}/approve", response_model=StagedChangeResponse)
async def approve_staged_change(
    change_id: UUID,
    body: ApproveStagedChangeRequest,
    admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> StagedChangeResponse:
    try:
        updated = await StagedChangeReviewService(
            db, CatalogInterfaceGateway(db)
        ).approve_staged_change(
            change_id,
            actor_user_id=admin.id,
            reason=body.reason,
            specialty_codes_override=body.specialtyCodesOverride,
            new_specialty_aliases=[
                (item.alias, item.specialtyCode) for item in body.newSpecialtyAliases
            ],
        )
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_staged_change(updated)


@admin_router.post("/staged-changes/{change_id}/merge", response_model=StagedChangeResponse)
async def merge_staged_change(
    change_id: UUID,
    body: MergeStagedChangeRequest,
    admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> StagedChangeResponse:
    try:
        updated = await StagedChangeReviewService(
            db, CatalogInterfaceGateway(db)
        ).merge_staged_change(
            change_id,
            target_doctor_id=body.targetDoctorId,
            actor_user_id=admin.id,
            reason=body.reason,
            new_specialty_aliases=[
                (item.alias, item.specialtyCode) for item in body.newSpecialtyAliases
            ],
        )
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_staged_change(updated)


@admin_router.post("/staged-changes/{change_id}/reject", response_model=StagedChangeResponse)
async def reject_staged_change(
    change_id: UUID,
    body: RejectStagedChangeRequest,
    admin: Annotated[IdentityUser, Depends(require_roles(Role.CATALOG_ADMINISTRATOR))],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> StagedChangeResponse:
    try:
        updated = await StagedChangeReviewService(
            db, CatalogInterfaceGateway(db)
        ).reject_staged_change(
            change_id,
            actor_user_id=admin.id,
            reason=body.reason,
        )
    except IngestionDomainError as exc:
        raise _translate_ingestion_error(exc) from exc
    return _serialize_staged_change(updated)

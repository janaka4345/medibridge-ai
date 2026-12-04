"""Clinical Reviewer governance API routes for the safety module."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import resolve_specialty_codes
from app.modules.identity.interface import IdentityUser, Role, require_roles
from app.modules.safety.domain.errors import (
    DraftModeNotAllowedError,
    DuplicateRulesetVersionError,
    InvalidRulesetTransitionError,
    RulesetNotFoundError,
    RulesetValidationError,
    SafetyDomainError,
    SelfApprovalNotAllowedError,
)
from app.modules.safety.domain.models import (
    ClinicalRulesetAuditEntry,
    ClinicalRulesetPayload,
    ClinicalRulesetRecord,
    RulesetAuditAction,
    RulesetStatus,
)
from app.modules.safety.infrastructure.repository import SafetyRulesetRepository
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_db
from app.shared.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError

router = APIRouter(prefix="/api/safety/rulesets", tags=["safety-governance"])


def get_safety_repository(
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> SafetyRulesetRepository:
    return SafetyRulesetRepository(
        db,
        specialty_resolver=lambda codes: resolve_specialty_codes(db, codes),
    )


def _translate_domain_error(exc: SafetyDomainError) -> AppError:
    if isinstance(exc, RulesetNotFoundError):
        return NotFoundError(str(exc))
    if isinstance(exc, DuplicateRulesetVersionError):
        return ConflictError(str(exc))
    if isinstance(exc, SelfApprovalNotAllowedError):
        return ForbiddenError(str(exc))
    if isinstance(exc, DraftModeNotAllowedError):
        return ForbiddenError(str(exc))
    if isinstance(exc, (InvalidRulesetTransitionError, RulesetValidationError)):
        return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)
    return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)


class CreateRulesetDraftRequest(BaseModel):
    payload: ClinicalRulesetPayload
    changeSummary: str | None = Field(default=None, max_length=1000)


class RulesetTransitionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class ClinicalRulesetResponse(BaseModel):
    id: UUID
    version: str
    status: RulesetStatus
    isActive: bool
    contentSha256: str
    payload: dict[str, Any]
    createdBy: UUID | None
    approvedBy: UUID | None
    changeSummary: str | None
    createdAt: datetime
    updatedAt: datetime
    submittedAt: datetime | None
    approvedAt: datetime | None
    activatedAt: datetime | None
    archivedAt: datetime | None


class ClinicalRulesetAuditLogResponse(BaseModel):
    id: UUID
    rulesetId: UUID
    action: RulesetAuditAction
    actorUserId: UUID | None
    actorLabel: str | None
    fromStatus: RulesetStatus | None
    toStatus: RulesetStatus
    reason: str | None
    createdAt: datetime


def _serialize_ruleset(record: ClinicalRulesetRecord) -> ClinicalRulesetResponse:
    return ClinicalRulesetResponse(
        id=record.id,
        version=record.version,
        status=record.status,
        isActive=record.is_active,
        contentSha256=record.content_sha256,
        payload=record.payload.model_dump(mode="json", by_alias=True),
        createdBy=record.created_by,
        approvedBy=record.approved_by,
        changeSummary=record.change_summary,
        createdAt=record.created_at,
        updatedAt=record.updated_at,
        submittedAt=record.submitted_at,
        approvedAt=record.approved_at,
        activatedAt=record.activated_at,
        archivedAt=record.archived_at,
    )


def _serialize_audit_entry(entry: ClinicalRulesetAuditEntry) -> ClinicalRulesetAuditLogResponse:
    return ClinicalRulesetAuditLogResponse(
        id=entry.id,
        rulesetId=entry.ruleset_id,
        action=entry.action,
        actorUserId=entry.actor_user_id,
        actorLabel=entry.actor_label,
        fromStatus=entry.from_status,
        toStatus=entry.to_status,
        reason=entry.reason,
        createdAt=entry.created_at,
    )


@router.get("", response_model=list[ClinicalRulesetResponse])
async def list_rulesets(
    _reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
) -> list[ClinicalRulesetResponse]:
    records = await repo.list_rulesets()
    return [_serialize_ruleset(r) for r in records]


@router.get("/active", response_model=ClinicalRulesetResponse)
async def get_active_ruleset(
    _reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ClinicalRulesetResponse:
    try:
        record = await repo.get_active_ruleset(settings=settings)
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    if record is None:
        raise NotFoundError("No active Clinical Ruleset is currently loaded.")
    return _serialize_ruleset(record)


@router.get("/{ruleset_id}", response_model=ClinicalRulesetResponse)
async def get_ruleset(
    ruleset_id: UUID,
    _reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
) -> ClinicalRulesetResponse:
    try:
        record = await repo.get_ruleset(ruleset_id)
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_ruleset(record)


@router.post("", response_model=ClinicalRulesetResponse, status_code=status.HTTP_201_CREATED)
async def create_ruleset_draft(
    body: CreateRulesetDraftRequest,
    reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
) -> ClinicalRulesetResponse:
    try:
        record = await repo.create_draft(
            body.payload,
            created_by=reviewer.id,
            change_summary=body.changeSummary,
        )
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_ruleset(record)


@router.post("/{ruleset_id}/submit", response_model=ClinicalRulesetResponse)
async def submit_ruleset_for_review(
    ruleset_id: UUID,
    reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
    body: RulesetTransitionRequest | None = None,
) -> ClinicalRulesetResponse:
    try:
        record = await repo.submit_for_review(
            ruleset_id,
            actor_user_id=reviewer.id,
            reason=body.reason if body else None,
        )
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_ruleset(record)


@router.post("/{ruleset_id}/approve", response_model=ClinicalRulesetResponse)
async def approve_ruleset(
    ruleset_id: UUID,
    reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
    body: RulesetTransitionRequest | None = None,
) -> ClinicalRulesetResponse:
    try:
        record = await repo.approve_ruleset(
            ruleset_id,
            approved_by=reviewer.id,
            reason=body.reason if body else None,
        )
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_ruleset(record)


@router.post("/{ruleset_id}/activate", response_model=ClinicalRulesetResponse)
async def activate_ruleset(
    ruleset_id: UUID,
    reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
    body: RulesetTransitionRequest | None = None,
) -> ClinicalRulesetResponse:
    try:
        record = await repo.activate_ruleset(
            ruleset_id,
            actor_user_id=reviewer.id,
            reason=body.reason if body else None,
        )
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_ruleset(record)


@router.get("/{ruleset_id}/audit-logs", response_model=list[ClinicalRulesetAuditLogResponse])
async def list_ruleset_audit_logs(
    ruleset_id: UUID,
    _reviewer: Annotated[IdentityUser, Depends(require_roles(Role.CLINICAL_REVIEWER))],
    repo: Annotated[SafetyRulesetRepository, Depends(get_safety_repository)],
) -> list[ClinicalRulesetAuditLogResponse]:
    try:
        entries = await repo.list_audit_logs(ruleset_id)
    except SafetyDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return [_serialize_audit_entry(e) for e in entries]

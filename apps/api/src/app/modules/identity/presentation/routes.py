import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.modules.identity.application.ports import UserDeactivatedHook
from app.modules.identity.domain.errors import (
    InvalidWebhookSignatureError,
    RoleSeparationViolationError,
)
from app.modules.identity.domain.models import ActorContext, IdentityUser, Role
from app.modules.identity.domain.rbac import evaluate_consent_status
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.infrastructure.security import (
    GUEST_COOKIE_NAME,
    GuestCookieSigner,
    SvixSignatureVerifier,
)
from app.modules.identity.presentation.dependencies import (
    get_current_actor,
    get_guest_cookie_signer,
    get_identity_repository,
    require_roles,
)
from app.shared.config import Settings, get_settings
from app.shared.exceptions import AppError, ConflictError, UnauthorizedError

router = APIRouter(prefix="/api", tags=["identity"])

_user_deactivated_hooks: list[UserDeactivatedHook] = []


def register_user_deactivated_hook(hook: UserDeactivatedHook) -> None:
    if hook not in _user_deactivated_hooks:
        _user_deactivated_hooks.append(hook)


def clear_user_deactivated_hooks() -> None:
    _user_deactivated_hooks.clear()


class ConsentStatusResponse(BaseModel):
    activeVersion: str
    acceptedVersion: str | None
    isAccepted: bool
    acceptedAt: datetime | None


class MeResponse(BaseModel):
    kind: Literal["user", "guest", "anonymous"]
    userId: UUID | None = None
    clerkUserId: str | None = None
    role: Role | None = None
    roles: list[Role] = Field(default_factory=list)
    isActive: bool | None = None
    guestSessionId: UUID | None = None
    guestExpiresAt: datetime | None = None
    consent: ConsentStatusResponse


class GuestSessionResponse(BaseModel):
    guestSessionId: UUID
    expiresAt: datetime


class ConsentAcceptRequest(BaseModel):
    consentVersion: str | None = None
    disclaimerAccepted: bool
    healthContextAccepted: bool


class RoleAssignmentRequest(BaseModel):
    role: Role
    reason: str = Field(min_length=3, max_length=500)


class RoleAuditResponse(BaseModel):
    id: UUID
    actorUserId: UUID | None
    targetUserId: UUID
    previousRole: Role
    newRole: Role
    action: str
    reason: str
    createdAt: datetime


class RoleAssignmentResponse(BaseModel):
    userId: UUID
    clerkUserId: str
    role: Role
    roles: list[Role]
    audit: RoleAuditResponse


class WebhookResponse(BaseModel):
    status: str
    eventType: str
    deactivated: bool


@router.get("/me", response_model=MeResponse)
async def get_me(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> MeResponse:
    latest = await repo.get_latest_consent(
        user_id=actor.user.id if actor.user is not None else None,
        guest_session_id=actor.guest_session.id if actor.guest_session is not None else None,
    )
    consent = evaluate_consent_status(settings.active_consent_version, latest)
    consent_resp = ConsentStatusResponse(
        activeVersion=consent.active_version,
        acceptedVersion=consent.accepted_version,
        isAccepted=consent.is_accepted,
        acceptedAt=consent.accepted_at,
    )

    if actor.user is not None:
        return MeResponse(
            kind="user",
            userId=actor.user.id,
            clerkUserId=actor.user.clerk_user_id,
            role=actor.user.role,
            roles=sorted(actor.user.roles, key=lambda r: r.value),
            isActive=actor.user.is_active,
            consent=consent_resp,
        )

    if actor.guest_session is not None:
        return MeResponse(
            kind="guest",
            guestSessionId=actor.guest_session.id,
            guestExpiresAt=actor.guest_session.expires_at,
            consent=consent_resp,
        )

    return MeResponse(kind="anonymous", consent=consent_resp)


@router.post(
    "/guest-sessions",
    response_model=GuestSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_guest_session(
    response: Response,
    guest_signer: Annotated[GuestCookieSigner, Depends(get_guest_cookie_signer)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GuestSessionResponse:
    session_id = uuid4()
    signed_cookie = guest_signer.sign(session_id)
    token_hash = guest_signer.hash_token(signed_cookie)
    expires_at = datetime.now(UTC) + timedelta(hours=settings.guest_session_ttl_hours)

    guest = await repo.create_guest_session(
        session_id=session_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    response.set_cookie(
        key=GUEST_COOKIE_NAME,
        value=signed_cookie,
        httponly=True,
        samesite="lax",
        secure=settings.app_env not in {"local", "test"},
        max_age=settings.guest_session_ttl_hours * 3600,
        path="/",
    )
    return GuestSessionResponse(guestSessionId=guest.id, expiresAt=guest.expires_at)


@router.get("/consent/status", response_model=ConsentStatusResponse)
async def get_consent_status(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConsentStatusResponse:
    latest = await repo.get_latest_consent(
        user_id=actor.user.id if actor.user is not None else None,
        guest_session_id=actor.guest_session.id if actor.guest_session is not None else None,
    )
    consent = evaluate_consent_status(settings.active_consent_version, latest)
    return ConsentStatusResponse(
        activeVersion=consent.active_version,
        acceptedVersion=consent.accepted_version,
        isAccepted=consent.is_accepted,
        acceptedAt=consent.accepted_at,
    )


@router.post("/consent", response_model=ConsentStatusResponse)
async def accept_consent(
    payload: ConsentAcceptRequest,
    actor: Annotated[ActorContext, Depends(get_current_actor)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ConsentStatusResponse:
    if actor.is_anonymous:
        raise UnauthorizedError(
            "An authenticated Patient or active Guest Session is required to record consent."
        )

    target_version = payload.consentVersion or settings.active_consent_version
    if target_version != settings.active_consent_version:
        raise AppError(
            f"Consent version must match active version '{settings.active_consent_version}'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not (payload.disclaimerAccepted and payload.healthContextAccepted):
        raise AppError(
            "Both the non-diagnostic disclaimer and health-context notice must be accepted.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    record = await repo.record_consent(
        user_id=actor.user.id if actor.user is not None else None,
        guest_session_id=actor.guest_session.id if actor.guest_session is not None else None,
        consent_version=target_version,
        disclaimer_accepted=payload.disclaimerAccepted,
        health_context_accepted=payload.healthContextAccepted,
    )
    consent = evaluate_consent_status(settings.active_consent_version, record)
    return ConsentStatusResponse(
        activeVersion=consent.active_version,
        acceptedVersion=consent.accepted_version,
        isAccepted=consent.is_accepted,
        acceptedAt=consent.accepted_at,
    )


@router.post("/webhooks/clerk", response_model=WebhookResponse)
async def handle_clerk_webhook(
    request: Request,
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WebhookResponse:
    if not settings.clerk_webhook_secret:
        raise AppError(
            "Clerk webhook secret is not configured.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    raw_body = await request.body()
    verifier = SvixSignatureVerifier(settings.clerk_webhook_secret)
    try:
        verifier.verify(raw_body, request.headers)
    except InvalidWebhookSignatureError as exc:
        raise UnauthorizedError(str(exc)) from exc

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError(
            "Invalid webhook JSON payload.", status_code=status.HTTP_400_BAD_REQUEST
        ) from exc

    event_type = str(event.get("type", ""))
    deactivated = False
    if event_type == "user.deleted":
        data = event.get("data") or {}
        clerk_user_id = data.get("id")
        if isinstance(clerk_user_id, str) and clerk_user_id.strip():
            user = await repo.deactivate_user_by_clerk_id(clerk_user_id.strip())
            if user is not None:
                deactivated = True
                for hook in list(_user_deactivated_hooks):
                    await hook(user.id)

    return WebhookResponse(status="ok", eventType=event_type, deactivated=deactivated)


@router.post("/admin/users/{user_id}/role", response_model=RoleAssignmentResponse)
async def assign_user_role(
    user_id: UUID,
    payload: RoleAssignmentRequest,
    operator: Annotated[IdentityUser, Depends(require_roles(Role.PLATFORM_OPERATOR))],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
) -> RoleAssignmentResponse:
    try:
        updated_user, audit = await repo.assign_role(
            actor_user_id=operator.id,
            target_user_id=user_id,
            new_role=payload.role,
            reason=payload.reason,
        )
    except RoleSeparationViolationError as exc:
        raise ConflictError(str(exc)) from exc

    return RoleAssignmentResponse(
        userId=updated_user.id,
        clerkUserId=updated_user.clerk_user_id,
        role=updated_user.role,
        roles=sorted(updated_user.roles, key=lambda r: r.value),
        audit=RoleAuditResponse(
            id=audit.id,
            actorUserId=audit.actor_user_id,
            targetUserId=audit.target_user_id,
            previousRole=audit.previous_role,
            newRole=audit.new_role,
            action=audit.action,
            reason=audit.reason,
            createdAt=audit.created_at,
        ),
    )


@router.get("/admin/users/{user_id}/role-audit", response_model=list[RoleAuditResponse])
async def list_user_role_audit(
    user_id: UUID,
    _operator: Annotated[IdentityUser, Depends(require_roles(Role.PLATFORM_OPERATOR))],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
) -> list[RoleAuditResponse]:
    entries = await repo.list_role_audit_logs(user_id)
    return [
        RoleAuditResponse(
            id=entry.id,
            actorUserId=entry.actor_user_id,
            targetUserId=entry.target_user_id,
            previousRole=entry.previous_role,
            newRole=entry.new_role,
            action=entry.action,
            reason=entry.reason,
            createdAt=entry.created_at,
        )
        for entry in entries
    ]

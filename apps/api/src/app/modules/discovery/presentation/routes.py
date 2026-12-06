"""FastAPI HTTP and AI SDK v1 SSE streaming endpoints for Doctor Discovery (Ticket 09, ADR-0005)."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse, StreamingResponse
from psycopg.errors import UndefinedTable
from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import DoctorProfile, get_doctors_by_ids
from app.modules.discovery.application.graph import build_discovery_graph
from app.modules.discovery.application.ports import ModelProvider, RateLimiter
from app.modules.discovery.application.streaming import (
    AI_SDK_UI_STREAM_HEADERS,
    stream_discovery_turn,
)
from app.modules.discovery.domain.errors import ModelProviderError
from app.modules.discovery.domain.models import (
    AgeBandStr,
    DiscoveryIntake,
    DiscoveryTurnResult,
    EntryModeStr,
    IntakeCardPayload,
    OnsetStr,
    PregnancyStr,
    SeverityStr,
    TurnBounds,
    UserModeStr,
)
from app.modules.discovery.gateways import CatalogInterfaceGateway, SafetyInterfaceGateway
from app.modules.discovery.infrastructure.checkpointer import open_discovery_checkpointer
from app.modules.discovery.infrastructure.fake_provider import FakeModelProvider
from app.modules.discovery.infrastructure.openai_provider import build_model_provider
from app.modules.discovery.infrastructure.orm import DiscoveryTurnORM
from app.modules.discovery.infrastructure.rate_limiter import (
    RateLimitConfig,
    RedisSlidingWindowRateLimiter,
)
from app.modules.discovery.infrastructure.repository import DiscoveryRepository
from app.modules.discovery.infrastructure.tracing import discovery_tracing_context
from app.modules.identity.interface import (
    GUEST_COOKIE_NAME,
    ActorContext,
    IdentityUser,
    claim_guest_session_for_transfer,
    require_active_consent,
    require_patient_content_access,
    resolve_guest_cookie_credentials,
)
from app.modules.safety.interface import (
    get_active_clinical_ruleset,
    redact_pii,
    sanitize_telemetry_payload,
)
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_db, get_async_sessionmaker
from app.shared.exceptions import AppError, ConflictError, NotFoundError, UnauthorizedError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/discovery", tags=["discovery"])


# ------------------------------------------------------------------
# Dependencies
# ------------------------------------------------------------------


async def require_signed_in_patient(
    actor: Annotated[ActorContext, Depends(require_patient_content_access)],
) -> IdentityUser:
    """Require an authenticated Patient (blocks guests with 401 and Platform Operator with 403)."""
    if actor.user is None:
        raise UnauthorizedError("Sign in as a patient to access saved history and bookmarks.")
    return actor.user


def get_discovery_repository(
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> DiscoveryRepository:
    return DiscoveryRepository(db)


def get_discovery_model_provider(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ModelProvider:
    if settings.app_env == "test" and request.headers.get("x-test-simulate-provider-failure"):
        return FakeModelProvider(
            raise_on_intake=ModelProviderError("Simulated provider outage", retryable=False),
            profile_name="fake-degraded",
        )
    return build_model_provider(settings)


async def get_discovery_rate_limiter(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[RateLimiter]:
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        yield RedisSlidingWindowRateLimiter(
            redis_client,
            config=RateLimitConfig.from_settings(settings),
        )
    finally:
        await redis_client.aclose()


def _build_turn_bounds(settings: Settings) -> TurnBounds:
    return TurnBounds(
        intake_timeout_seconds=settings.discovery_intake_timeout_seconds,
        intake_max_tokens=settings.discovery_intake_max_tokens,
        navigation_timeout_seconds=settings.discovery_navigation_timeout_seconds,
        navigation_max_tokens=settings.discovery_navigation_max_tokens,
        synthesis_timeout_seconds=settings.discovery_synthesis_timeout_seconds,
        synthesis_max_tokens=settings.discovery_synthesis_max_tokens,
        turn_timeout_seconds=settings.discovery_turn_timeout_seconds,
        max_llm_calls=settings.discovery_max_llm_calls_per_turn,
        max_clarification_turns=settings.discovery_max_clarification_turns,
    )


def _client_ip_from_request(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client is not None:
        return request.client.host
    return None


def _auto_title_from_message(message: str) -> str | None:
    cleaned = " ".join(redact_pii(message).strip().split())
    if not cleaned:
        return None
    if len(cleaned) <= 80:
        return cleaned
    return cleaned[:77].rstrip() + "..."


async def _enforce_rate_limit(
    *,
    limiter: RateLimiter,
    actor: ActorContext,
    request: Request,
) -> JSONResponse | None:
    user_id, guest_session_id = actor.subject_ids
    user_mode: UserModeStr = "patient" if user_id is not None else "guest"
    subject_id = str(user_id if user_id is not None else guest_session_id)
    client_ip = _client_ip_from_request(request) if user_mode == "guest" else None
    result = await limiter.check_and_consume(
        user_mode=user_mode,
        subject_id=subject_id,
        client_ip=client_ip,
    )
    if result.allowed:
        return None
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        headers={"Retry-After": str(max(1, result.retry_after_seconds))},
        content={
            "detail": "Discovery rate limit exceeded. Please try again later.",
            "limitName": result.limit_name,
            "retryAfterSeconds": max(1, result.retry_after_seconds),
        },
    )


# ------------------------------------------------------------------
# Request & Response Schemas
# ------------------------------------------------------------------


class ThreadSummaryResponse(BaseModel):
    id: UUID
    title: str | None
    createdAt: datetime
    updatedAt: datetime
    turnCount: int
    lastSafetyOutcome: str | None


class ThreadListResponse(BaseModel):
    items: list[ThreadSummaryResponse]


class TurnRecordResponse(BaseModel):
    id: UUID
    turnIndex: int
    entryMode: str
    userMessage: str
    safety: dict[str, Any]
    intake: dict[str, Any]
    specialties: dict[str, Any] | None
    shortlist: dict[str, Any] | None
    degraded: dict[str, Any] | None
    assistantText: str
    rulesetVersion: str | None
    guardrailPassed: bool
    guardrailRetried: bool
    createdAt: datetime


class ThreadDetailResponse(BaseModel):
    id: UUID
    title: str | None
    createdAt: datetime
    updatedAt: datetime
    turns: list[TurnRecordResponse]


class DiscoveryMessageRequest(BaseModel):
    """Accepts either `{message: "..."}` or Vercel AI SDK `useChat` `{messages: [...]}`."""

    message: str | None = Field(default=None, max_length=4000)
    messages: list[dict[str, Any]] | None = None

    def extract_user_message(self) -> str:
        if self.message is not None and self.message.strip():
            return self.message.strip()
        if self.messages:
            for item in reversed(self.messages):
                if not isinstance(item, dict):
                    continue
                if item.get("role") != "user":
                    continue
                content = item.get("content")
                if isinstance(content, str) and content.strip():
                    return content.strip()
                parts = item.get("parts")
                if isinstance(parts, list):
                    texts = [
                        str(part.get("text", "")).strip()
                        for part in parts
                        if isinstance(part, dict) and part.get("type") == "text"
                    ]
                    joined = " ".join(t for t in texts if t)
                    if joined:
                        return joined
        return ""


class IntakeEditRequest(BaseModel):
    """Partial inline Structured Intake edit payload (accepts snake_case and camelCase keys)."""

    model_config = ConfigDict(populate_by_name=True)

    age_band: AgeBandStr | None = Field(default=None, alias="ageBand")
    severity: SeverityStr | None = None
    onset: OnsetStr | None = None
    duration_hours: float | None = Field(default=None, ge=0.0, alias="durationHours")
    is_pregnant: PregnancyStr | None = Field(default=None, alias="isPregnant")
    symptoms: list[str] | None = None
    district: str | None = None
    city: str | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6, alias="dayOfWeek")
    verified_only: bool | None = Field(default=None, alias="verifiedOnly")

    def apply_to(self, base: DiscoveryIntake) -> DiscoveryIntake:
        """Apply only explicitly supplied fields onto the thread's existing intake."""
        updates: dict[str, Any] = {}
        fields_set = self.model_fields_set
        if "age_band" in fields_set and self.age_band is not None:
            updates["age_band"] = self.age_band
        if "severity" in fields_set and self.severity is not None:
            updates["severity"] = self.severity
        if "onset" in fields_set and self.onset is not None:
            updates["onset"] = self.onset
        if "duration_hours" in fields_set:
            updates["duration_hours"] = self.duration_hours
        if "is_pregnant" in fields_set and self.is_pregnant is not None:
            updates["is_pregnant"] = self.is_pregnant
        if "symptoms" in fields_set and self.symptoms is not None:
            updates["symptoms"] = tuple(self.symptoms)
        if "district" in fields_set:
            updates["district"] = self.district
        if "city" in fields_set:
            updates["city"] = self.city
        if "day_of_week" in fields_set:
            updates["day_of_week"] = self.day_of_week
        if "verified_only" in fields_set and self.verified_only is not None:
            updates["verified_only"] = self.verified_only
        return DiscoveryIntake.model_validate({**base.model_dump(mode="python"), **updates})


class SaveDoctorRequest(BaseModel):
    doctorId: UUID
    note: str | None = Field(default=None, max_length=500)


class SavedDoctorSummaryResponse(BaseModel):
    doctorId: UUID
    canonicalName: str
    title: str | None
    qualificationsText: str | None
    verificationStatus: str
    verificationBadgeLabel: str
    specialtyCodes: list[str]


class SavedDoctorItemResponse(BaseModel):
    id: UUID
    doctorId: UUID
    note: str | None
    createdAt: datetime
    doctor: SavedDoctorSummaryResponse | None


class SavedDoctorListResponse(BaseModel):
    items: list[SavedDoctorItemResponse]


class GuestTransferResponse(BaseModel):
    guestSessionId: UUID
    transferredThreadCount: int
    transferredThreadIds: list[UUID]


def _to_turn_response(row: DiscoveryTurnORM) -> TurnRecordResponse:
    return TurnRecordResponse(
        id=row.id,
        turnIndex=row.turn_index,
        entryMode=row.entry_mode,
        userMessage=row.user_message,
        safety=row.safety_payload,
        intake=row.intake_payload,
        specialties=row.specialties_payload,
        shortlist=row.shortlist_payload,
        degraded=row.degraded_payload,
        assistantText=row.assistant_text,
        rulesetVersion=row.ruleset_version,
        guardrailPassed=row.guardrail_passed,
        guardrailRetried=row.guardrail_retried,
        createdAt=row.created_at,
    )


def _to_saved_doctor_summary(doc: DoctorProfile) -> SavedDoctorSummaryResponse:
    return SavedDoctorSummaryResponse(
        doctorId=doc.id,
        canonicalName=doc.canonical_name,
        title=doc.title,
        qualificationsText=doc.qualifications_text,
        verificationStatus=doc.effective_verification_status.value,
        verificationBadgeLabel=doc.verification_badge_label,
        specialtyCodes=[link.specialty.code for link in doc.specialties],
    )


# ------------------------------------------------------------------
# Streaming Helper
# ------------------------------------------------------------------


async def _build_turn_stream_response(
    *,
    thread_id: UUID,
    actor: ActorContext,
    user_message: str,
    entry_mode: EntryModeStr,
    edited_intake: DiscoveryIntake | None,
    db: AsyncSession,
    model_provider: ModelProvider,
    settings: Settings,
) -> StreamingResponse:
    ruleset = await get_active_clinical_ruleset(db, settings=settings)
    user_mode: UserModeStr = "patient" if actor.user is not None else "guest"
    bounds = _build_turn_bounds(settings)
    session_factory = get_async_sessionmaker()
    auto_title = _auto_title_from_message(user_message) if entry_mode == "message" else None

    async def _event_generator() -> AsyncIterator[str]:
        async with (
            session_factory() as stream_db,
            open_discovery_checkpointer(settings.database_url, run_setup=False) as checkpointer,
        ):
            safety_gw = SafetyInterfaceGateway(
                ruleset=ruleset,
                allow_draft=settings.dev_allow_draft,
            )
            catalog_gw = CatalogInterfaceGateway(stream_db)
            compiled_graph = build_discovery_graph(
                safety_gateway=safety_gw,
                catalog_gateway=catalog_gw,
                model_provider=model_provider,
                bounds=bounds,
                checkpointer=checkpointer,
            )
            stream_repo = DiscoveryRepository(stream_db)

            async def _persist_turn(result: DiscoveryTurnResult) -> None:
                intake_card = IntakeCardPayload(
                    intake=result.intake,
                    editable=True,
                    clarification_turns_used=result.clarification_turns_used,
                )
                await stream_repo.record_turn(
                    thread_id=thread_id,
                    entry_mode=entry_mode,
                    user_message=user_message,
                    safety=result.safety,
                    intake_card=intake_card,
                    specialties=result.specialties,
                    shortlist=result.shortlist,
                    degraded=result.degraded,
                    assistant_text=result.assistant_text,
                    ruleset_version=result.ruleset_version,
                    guardrail_passed=result.guardrail_passed,
                    guardrail_retried=result.guardrail_retried,
                    auto_title=auto_title,
                )

            with discovery_tracing_context(
                settings=settings,
                thread_id=str(thread_id),
                user_mode=user_mode,
                ruleset_version=ruleset.version if ruleset is not None else None,
                safety_outcome=None,
                model_profile=model_provider.profile_name,
                pii_redactor=redact_pii,
                payload_sanitizer=sanitize_telemetry_payload,
            ) as trace_meta:
                async for frame in stream_discovery_turn(
                    compiled_graph,
                    thread_id=str(thread_id),
                    user_message=user_message,
                    entry_mode=entry_mode,
                    edited_intake=edited_intake,
                    run_metadata=trace_meta,
                    on_complete=_persist_turn,
                ):
                    yield frame

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers=AI_SDK_UI_STREAM_HEADERS,
    )


# ------------------------------------------------------------------
# AI SDK v1 SSE Streaming Endpoints
# ------------------------------------------------------------------


@router.post("/threads/{thread_id}/messages")
async def stream_discovery_message(
    thread_id: UUID,
    payload: DiscoveryMessageRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_active_consent)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
    model_provider: Annotated[ModelProvider, Depends(get_discovery_model_provider)],
    rate_limiter: Annotated[RateLimiter, Depends(get_discovery_rate_limiter)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    user_message = payload.extract_user_message()
    if not user_message:
        raise AppError("Message must not be empty.", status_code=status.HTTP_400_BAD_REQUEST)

    rate_limit_resp = await _enforce_rate_limit(
        limiter=rate_limiter,
        actor=actor,
        request=request,
    )
    if rate_limit_resp is not None:
        return rate_limit_resp

    user_id, guest_session_id = actor.subject_ids
    expires_at = actor.guest_session.expires_at if actor.guest_session is not None else None
    thread = await repo.get_or_create_owned_thread(
        thread_id,
        user_id=user_id,
        guest_session_id=guest_session_id,
        expires_at=expires_at,
    )
    if thread is None:
        raise NotFoundError("Discovery thread not found.")

    return await _build_turn_stream_response(
        thread_id=thread.id,
        actor=actor,
        user_message=user_message,
        entry_mode="message",
        edited_intake=None,
        db=db,
        model_provider=model_provider,
        settings=settings,
    )


@router.patch("/threads/{thread_id}/intake")
async def stream_intake_edit(
    thread_id: UUID,
    payload: IntakeEditRequest,
    request: Request,
    actor: Annotated[ActorContext, Depends(require_active_consent)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
    model_provider: Annotated[ModelProvider, Depends(get_discovery_model_provider)],
    rate_limiter: Annotated[RateLimiter, Depends(get_discovery_rate_limiter)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    rate_limit_resp = await _enforce_rate_limit(
        limiter=rate_limiter,
        actor=actor,
        request=request,
    )
    if rate_limit_resp is not None:
        return rate_limit_resp

    user_id, guest_session_id = actor.subject_ids
    thread = await repo.get_owned_thread(
        thread_id,
        user_id=user_id,
        guest_session_id=guest_session_id,
    )
    if thread is None:
        raise NotFoundError("Discovery thread not found.")

    latest_turn = await repo.get_latest_turn(thread.id)
    base_intake = DiscoveryIntake()
    if latest_turn is not None and isinstance(latest_turn.intake_payload, dict):
        raw_intake = latest_turn.intake_payload.get("intake")
        if isinstance(raw_intake, dict):
            base_intake = DiscoveryIntake.model_validate(raw_intake)

    edited_intake = payload.apply_to(base_intake)
    return await _build_turn_stream_response(
        thread_id=thread.id,
        actor=actor,
        user_message="",
        entry_mode="intake_edit",
        edited_intake=edited_intake,
        db=db,
        model_provider=model_provider,
        settings=settings,
    )


# ------------------------------------------------------------------
# Signed-in Patient History Endpoints
# ------------------------------------------------------------------


@router.get("/threads", response_model=ThreadListResponse)
async def list_discovery_threads(
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
) -> ThreadListResponse:
    summaries = await repo.list_user_threads(user.id)
    return ThreadListResponse(
        items=[
            ThreadSummaryResponse(
                id=item.id,
                title=item.title,
                createdAt=item.created_at,
                updatedAt=item.updated_at,
                turnCount=item.turn_count,
                lastSafetyOutcome=item.last_safety_outcome,
            )
            for item in summaries
        ]
    )


@router.get("/threads/{thread_id}", response_model=ThreadDetailResponse)
async def get_discovery_thread(
    thread_id: UUID,
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
) -> ThreadDetailResponse:
    thread = await repo.get_owned_thread(thread_id, user_id=user.id)
    if thread is None:
        raise NotFoundError("Discovery thread not found.")
    turns = await repo.list_thread_turns(thread.id)
    return ThreadDetailResponse(
        id=thread.id,
        title=thread.title,
        createdAt=thread.created_at,
        updatedAt=thread.updated_at,
        turns=[_to_turn_response(t) for t in turns],
    )


@router.delete("/threads/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_discovery_thread(
    thread_id: UUID,
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Response:
    deleted = await repo.soft_delete_thread(thread_id, user_id=user.id)
    if not deleted:
        raise NotFoundError("Discovery thread not found.")

    try:
        async with open_discovery_checkpointer(settings.database_url, run_setup=False) as cp:
            await cp.adelete_thread(str(thread_id))
    except UndefinedTable:
        logger.debug("LangGraph checkpoint tables not initialized yet; skipping adelete_thread.")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------
# Signed-in Patient Saved Doctors Endpoints
# ------------------------------------------------------------------


@router.get("/saved-doctors", response_model=SavedDoctorListResponse)
async def list_saved_doctors(
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
) -> SavedDoctorListResponse:
    rows = await repo.list_saved_doctors(user.id)
    doctor_ids = [row.doctor_id for row in rows]
    hydrated = await get_doctors_by_ids(db, doctor_ids) if doctor_ids else []
    by_id = {doc.id: doc for doc in hydrated}
    return SavedDoctorListResponse(
        items=[
            SavedDoctorItemResponse(
                id=row.id,
                doctorId=row.doctor_id,
                note=row.note,
                createdAt=row.created_at,
                doctor=(
                    _to_saved_doctor_summary(by_id[row.doctor_id])
                    if row.doctor_id in by_id
                    else None
                ),
            )
            for row in rows
        ]
    )


@router.post(
    "/saved-doctors",
    response_model=SavedDoctorItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def save_doctor(
    payload: SaveDoctorRequest,
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
) -> SavedDoctorItemResponse:
    hydrated = await get_doctors_by_ids(db, [payload.doctorId])
    if not hydrated:
        raise NotFoundError("Doctor not found.")
    doctor = hydrated[0]
    row, _created = await repo.save_doctor(
        user_id=user.id,
        doctor_id=doctor.id,
        note=payload.note,
    )
    return SavedDoctorItemResponse(
        id=row.id,
        doctorId=row.doctor_id,
        note=row.note,
        createdAt=row.created_at,
        doctor=_to_saved_doctor_summary(doctor),
    )


@router.delete("/saved-doctors/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_doctor(
    doctor_id: UUID,
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
) -> Response:
    deleted = await repo.delete_saved_doctor(user_id=user.id, doctor_id=doctor_id)
    if not deleted:
        raise NotFoundError("Saved doctor not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------
# Atomic Opt-in Guest-to-Patient Transfer Endpoint
# ------------------------------------------------------------------


@router.post("/guest-transfer", response_model=GuestTransferResponse)
async def transfer_guest_threads(
    request: Request,
    response: Response,
    user: Annotated[IdentityUser, Depends(require_signed_in_patient)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
    repo: Annotated[DiscoveryRepository, Depends(get_discovery_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GuestTransferResponse:
    raw_cookie = request.cookies.get(GUEST_COOKIE_NAME)
    creds = resolve_guest_cookie_credentials(
        raw_cookie,
        signing_key=settings.guest_cookie_signing_key,
    )
    if creds is None:
        raise AppError(
            "No valid guest session cookie found to transfer.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    guest_session_id, token_hash = creds
    claim_status, _guest_info = await claim_guest_session_for_transfer(
        db,
        session_id=guest_session_id,
        token_hash=token_hash,
        target_user_id=user.id,
    )
    if claim_status == "not_found":
        raise NotFoundError("Guest session not found.")
    if claim_status == "expired":
        raise AppError(
            "Guest session has expired and can no longer be transferred.",
            status_code=status.HTTP_410_GONE,
        )
    if claim_status == "already_transferred":
        raise ConflictError("Guest session has already been transferred.")

    transferred_ids = await repo.transfer_guest_threads_to_user(
        guest_session_id=guest_session_id,
        user_id=user.id,
        commit=False,
    )
    await db.commit()

    response.delete_cookie(key=GUEST_COOKIE_NAME, path="/")
    return GuestTransferResponse(
        guestSessionId=guest_session_id,
        transferredThreadCount=len(transferred_ids),
        transferredThreadIds=transferred_ids,
    )

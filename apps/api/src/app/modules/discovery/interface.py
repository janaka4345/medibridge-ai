"""Public facade for the discovery module (ADR-0001, ADR-0005)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import langsmith
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.discovery.application.eval_harness import (
    AssertionScore,
    grade_assertion,
    load_golden_dataset,
    run_discovery_turn,
)
from app.modules.discovery.application.graph import (
    build_discovery_graph,
    build_turn_input,
    run_graph_turn,
)
from app.modules.discovery.application.ports import (
    CanonicalSpecialtyOption,
    CatalogGateway,
    ModelProvider,
    ProseGuardrailCheck,
    RateLimiter,
    SafetyGateway,
)
from app.modules.discovery.application.streaming import (
    AI_SDK_UI_STREAM_HEADERS,
    SSE_DONE_FRAME,
    format_sse_event,
    stream_discovery_turn,
)
from app.modules.discovery.domain.errors import (
    DiscoveryDomainError,
    ModelProviderError,
    ModelProviderRateLimitError,
    ModelProviderTimeoutError,
    RateLimitExceededError,
    TurnBudgetExceededError,
)
from app.modules.discovery.domain.models import (
    DegradedCardPayload,
    DiscoveryIntake,
    DiscoveryTurnResult,
    EntryModeStr,
    EvalTurnOutput,
    IntakeCardPayload,
    IntakeExtractionOutput,
    RateLimitResult,
    SafetyCardPayload,
    ShortlistAffiliationPayload,
    ShortlistCardPayload,
    ShortlistDoctorPayload,
    ShortlistSchedulePayload,
    SpecialtiesCardPayload,
    SpecialtyItemPayload,
    SpecialtyRankingOutput,
    TurnBounds,
    UserModeStr,
)
from app.modules.discovery.domain.xml_isolation import (
    generate_uuid7,
    isolate_untrusted_patient_text,
)
from app.modules.discovery.gateways import (
    CANONICAL_SPECIALTY_CODES,
    CatalogInterfaceGateway,
    SafetyInterfaceGateway,
)
from app.modules.discovery.infrastructure.checkpointer import (
    DiscoveryThreadRepository,
    build_guest_discovery_purge_hook,
    open_discovery_checkpointer,
    psycopg_conn_string,
    purge_guest_discovery_threads,
    setup_discovery_checkpointer,
)
from app.modules.discovery.infrastructure.fake_provider import FakeModelProvider
from app.modules.discovery.infrastructure.openai_provider import (
    OpenAIModelProvider,
    build_model_provider,
)
from app.modules.discovery.infrastructure.rate_limiter import (
    RateLimitConfig,
    RedisSlidingWindowRateLimiter,
)
from app.modules.discovery.infrastructure.repository import (
    DiscoveryRepository,
    ThreadSummaryRecord,
)
from app.modules.discovery.infrastructure.tracing import (
    build_agent_address,
    build_langsmith_anonymizer,
    build_langsmith_client,
    build_trace_metadata,
    discovery_tracing_context,
    should_enable_tracing,
)
from app.modules.discovery.presentation.routes import (
    get_discovery_model_provider,
    get_discovery_rate_limiter,
)
from app.modules.discovery.presentation.routes import router as discovery_router
from app.modules.identity.interface import register_guest_purge_hook
from app.modules.safety.interface import redact_pii, sanitize_telemetry_payload
from app.shared.config import Settings


def register_discovery_guest_purge_hook(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    database_url: str,
) -> None:
    """Register discovery's AsyncPostgresSaver `adelete_thread` purge callback with identity."""
    hook = build_guest_discovery_purge_hook(session_factory, database_url=database_url)
    register_guest_purge_hook(hook)


@contextmanager
def trace_discovery_turn(
    *,
    settings: Settings,
    thread_id: str,
    user_mode: UserModeStr,
    ruleset_version: str | None,
    safety_outcome: str | None,
    model_profile: str,
    client: langsmith.Client | None = None,
) -> Iterator[dict[str, Any]]:
    """Enter LangSmith agent-based tracing context wired with safety's centralized PII redactor."""
    with discovery_tracing_context(
        settings=settings,
        thread_id=thread_id,
        user_mode=user_mode,
        ruleset_version=ruleset_version,
        safety_outcome=safety_outcome,
        model_profile=model_profile,
        pii_redactor=redact_pii,
        payload_sanitizer=sanitize_telemetry_payload,
        client=client,
    ) as metadata:
        yield metadata


def build_turn_bounds_from_settings(settings: Settings) -> TurnBounds:
    """Construct TurnBounds from application Settings."""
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


__all__ = [
    "AI_SDK_UI_STREAM_HEADERS",
    "CANONICAL_SPECIALTY_CODES",
    "SSE_DONE_FRAME",
    "AssertionScore",
    "CanonicalSpecialtyOption",
    "CatalogGateway",
    "CatalogInterfaceGateway",
    "DegradedCardPayload",
    "DiscoveryDomainError",
    "DiscoveryIntake",
    "DiscoveryRepository",
    "DiscoveryThreadRepository",
    "DiscoveryTurnResult",
    "EntryModeStr",
    "EvalTurnOutput",
    "FakeModelProvider",
    "IntakeCardPayload",
    "IntakeExtractionOutput",
    "ModelProvider",
    "ModelProviderError",
    "ModelProviderRateLimitError",
    "ModelProviderTimeoutError",
    "OpenAIModelProvider",
    "ProseGuardrailCheck",
    "RateLimitConfig",
    "RateLimitExceededError",
    "RateLimitResult",
    "RateLimiter",
    "RedisSlidingWindowRateLimiter",
    "SafetyCardPayload",
    "SafetyGateway",
    "SafetyInterfaceGateway",
    "ShortlistAffiliationPayload",
    "ShortlistCardPayload",
    "ShortlistDoctorPayload",
    "ShortlistSchedulePayload",
    "SpecialtiesCardPayload",
    "SpecialtyItemPayload",
    "SpecialtyRankingOutput",
    "ThreadSummaryRecord",
    "TurnBounds",
    "TurnBudgetExceededError",
    "UserModeStr",
    "build_agent_address",
    "build_discovery_graph",
    "build_guest_discovery_purge_hook",
    "build_langsmith_anonymizer",
    "build_langsmith_client",
    "build_model_provider",
    "build_trace_metadata",
    "build_turn_bounds_from_settings",
    "build_turn_input",
    "discovery_router",
    "discovery_tracing_context",
    "format_sse_event",
    "generate_uuid7",
    "get_discovery_model_provider",
    "get_discovery_rate_limiter",
    "grade_assertion",
    "isolate_untrusted_patient_text",
    "load_golden_dataset",
    "open_discovery_checkpointer",
    "psycopg_conn_string",
    "purge_guest_discovery_threads",
    "register_discovery_guest_purge_hook",
    "run_discovery_turn",
    "run_graph_turn",
    "setup_discovery_checkpointer",
    "should_enable_tracing",
    "stream_discovery_turn",
    "trace_discovery_turn",
]

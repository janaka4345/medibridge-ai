"""Application-layer ports (Protocols) for the discovery module (ADR-0005)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from app.modules.discovery.domain.models import (
    DiscoveryIntake,
    IntakeExtractionOutput,
    RateLimitResult,
    SafetyCardPayload,
    ShortlistCardPayload,
    SpecialtiesCardPayload,
    SpecialtyRankingOutput,
    UserModeStr,
)


@dataclass(frozen=True, slots=True)
class ProseGuardrailCheck:
    passed: bool
    violations: tuple[str, ...]
    fallback_copy: str | None = None


@dataclass(frozen=True, slots=True)
class CanonicalSpecialtyOption:
    code: str
    display_name: str
    specialty_id: UUID | None = None


class ModelProvider(Protocol):
    """Narrow LLM port allowing per-node model routing and deterministic fakes."""

    @property
    def profile_name(self) -> str: ...

    async def extract_intake(
        self,
        *,
        isolated_patient_xml: str,
        previous_intake: DiscoveryIntake | None,
        clarification_turns_used: int,
        max_tokens: int,
    ) -> IntakeExtractionOutput: ...

    async def rank_specialties(
        self,
        *,
        isolated_patient_xml: str,
        intake: DiscoveryIntake,
        candidate_specialties: Sequence[CanonicalSpecialtyOption],
        max_tokens: int,
    ) -> SpecialtyRankingOutput: ...

    async def synthesize_response(
        self,
        *,
        isolated_patient_xml: str,
        safety: SafetyCardPayload,
        intake: DiscoveryIntake,
        specialties: SpecialtiesCardPayload,
        shortlist: ShortlistCardPayload,
        previous_violations: tuple[str, ...],
        max_tokens: int,
    ) -> str: ...


class SafetyGateway(Protocol):
    """Port over `safety.interface` keeping discovery.application free of framework imports."""

    def evaluate_pass1(self, message: str) -> SafetyCardPayload: ...

    def evaluate_pass2(
        self, intake: DiscoveryIntake, *, message: str = ""
    ) -> SafetyCardPayload: ...

    def map_symptoms_to_specialties(
        self,
        intake: DiscoveryIntake,
        *,
        message: str = "",
    ) -> SpecialtiesCardPayload: ...

    def scan_assistant_prose(
        self,
        prose: str,
        *,
        allowed_doctor_ids: Sequence[UUID | str],
        allowed_doctor_names: Sequence[str],
    ) -> ProseGuardrailCheck: ...

    def redact_pii(self, text: str) -> str: ...

    def get_ruleset_version(self) -> str | None: ...


class CatalogGateway(Protocol):
    """Port over `catalog.interface` for canonical specialties and DB-ID doctor search."""

    async def list_canonical_specialties(self) -> tuple[CanonicalSpecialtyOption, ...]: ...

    async def search_doctors(
        self,
        *,
        specialty_codes: Sequence[str],
        district: str | None = None,
        city: str | None = None,
        day_of_week: int | None = None,
        verified_only: bool = False,
        limit: int = 8,
    ) -> ShortlistCardPayload: ...


class RateLimiter(Protocol):
    """Sliding-window rate limiter port for Guest Sessions and signed-in Patients."""

    async def check_and_consume(
        self,
        *,
        user_mode: UserModeStr,
        subject_id: str,
        client_ip: str | None = None,
    ) -> RateLimitResult: ...


class DiscoveryTraceHook(Protocol):
    """Optional LangSmith tracing seam invoked around graph execution."""

    def is_enabled(self, *, user_mode: UserModeStr) -> bool: ...

    def build_run_metadata(
        self,
        *,
        thread_id: str,
        user_mode: UserModeStr,
        ruleset_version: str | None,
        safety_outcome: str | None,
        model_profile: str,
    ) -> dict[str, Any]: ...

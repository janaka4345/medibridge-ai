"""Pure domain models for the discovery LangGraph workflow and eval harness."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

SafetyOutcomeStr = Literal["emergency", "urgent_same_day", "routine"]
AgeBandStr = Literal[
    "infant_under_1",
    "child_1_to_12",
    "adolescent_13_to_17",
    "adult_18_to_64",
    "older_adult_65_plus",
    "unknown",
]
SeverityStr = Literal["mild", "moderate", "severe", "unknown"]
OnsetStr = Literal["sudden", "gradual", "unknown"]
PregnancyStr = Literal["true", "false", "unknown"]
StatusPhaseStr = Literal[
    "safety_check",
    "intake",
    "specialty_navigation",
    "catalog_search",
    "synthesizing",
]
EntryModeStr = Literal["message", "intake_edit"]
UserModeStr = Literal["guest", "patient"]


@dataclass(frozen=True, slots=True)
class TurnBounds:
    """Deterministic per-node and per-turn operational bounds (ADR-0005)."""

    intake_timeout_seconds: float = 10.0
    intake_max_tokens: int = 600
    navigation_timeout_seconds: float = 10.0
    navigation_max_tokens: int = 400
    synthesis_timeout_seconds: float = 15.0
    synthesis_max_tokens: int = 600
    turn_timeout_seconds: float = 30.0
    max_llm_calls: int = 4
    max_clarification_turns: int = 2
    max_prose_guardrail_retries: int = 1
    max_transient_retries: int = 1


class DiscoveryIntake(BaseModel):
    """Normalized Structured Intake + optional search preferences."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    age_band: AgeBandStr = "unknown"
    severity: SeverityStr = "unknown"
    onset: OnsetStr = "unknown"
    duration_hours: float | None = Field(default=None, ge=0.0)
    is_pregnant: PregnancyStr = "unknown"
    symptoms: tuple[str, ...] = ()
    district: str | None = None
    city: str | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    verified_only: bool = False

    @field_validator("symptoms", mode="before")
    @classmethod
    def _normalize_symptoms(cls, value: object) -> tuple[str, ...]:
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            normalized: list[str] = []
            for item in value:
                cleaned = " ".join(str(item).strip().lower().split())
                if cleaned:
                    normalized.append(cleaned)
            return tuple(dict.fromkeys(normalized))
        raise ValueError("symptoms must be a list or tuple of strings")

    @field_validator("district", "city", mode="before")
    @classmethod
    def _clean_location(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).strip().split())
        return cleaned or None


class IntakeExtractionOutput(BaseModel):
    """Structured JSON returned by ModelProvider.extract_intake."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    intake: DiscoveryIntake
    needs_clarification: bool = False
    clarification_question: str | None = None
    missing_fields: tuple[str, ...] = ()


class SpecialtyRankingOutput(BaseModel):
    """Structured JSON returned by ModelProvider.rank_specialties (tie-breaker/unmapped only)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ranked_specialty_codes: tuple[str, ...] = ()
    rationale: str | None = None


class SafetyCardPayload(BaseModel):
    """AI SDK v1 `data-safety` card payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: SafetyOutcomeStr
    ruleset_version: str | None = None
    watermark_unreviewed: bool = False
    unreviewed_notice: str | None = None
    escalation_copy: str | None = None
    hotline: str | None = None
    allow_continue: bool = True
    matched_rule_ids: tuple[str, ...] = ()
    fail_closed: bool = False


class IntakeCardPayload(BaseModel):
    """AI SDK v1 `data-intake` card payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    intake: DiscoveryIntake
    editable: bool = True
    clarification_turns_used: int = 0


class SpecialtyItemPayload(BaseModel):
    """A single canonical specialty suggestion."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    specialty_code: str
    specialty_id: UUID | None = None
    display_name: str
    weight: Literal["primary", "secondary"] = "primary"
    matched_mapping_ids: tuple[str, ...] = ()
    boosted_by_demographics: bool = False
    is_fallback: bool = False


class SpecialtiesCardPayload(BaseModel):
    """AI SDK v1 `data-specialties` card payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    items: tuple[SpecialtyItemPayload, ...]
    fallback_included: bool = True
    uncertainty_note: str


class ShortlistSchedulePayload(BaseModel):
    """Published Schedule summary on a shortlist card (never a live slot)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schedule_id: UUID
    day_of_week: int
    start_time: str
    end_time: str | None = None
    fee_min_lkr: int | None = None
    fee_max_lkr: int | None = None
    booking_url: str | None = None
    source_url: str | None = None
    last_observed_at: str
    freshness: Literal["fresh", "stale", "hidden_expired"]
    is_stale: bool


class ShortlistAffiliationPayload(BaseModel):
    """Hospital affiliation on a shortlist card."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hospital_id: UUID
    hospital_name: str
    branch_name: str | None = None
    city: str | None = None
    district: str | None = None
    distance_km: float | None = None
    booking_url: str | None = None
    source_label: str | None = None
    schedules: tuple[ShortlistSchedulePayload, ...] = ()
    schedule_notice: str | None = None


class ShortlistDoctorPayload(BaseModel):
    """Strictly DB-ID hydrated doctor record for `data-shortlist`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    doctor_id: UUID
    canonical_name: str
    title: str | None = None
    qualifications_text: str | None = None
    verification_status: str
    verification_badge_label: str
    specialty_codes: tuple[str, ...] = ()
    nearest_distance_km: float | None = None
    affiliations: tuple[ShortlistAffiliationPayload, ...] = ()


class ShortlistCardPayload(BaseModel):
    """AI SDK v1 `data-shortlist` card payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    doctors: tuple[ShortlistDoctorPayload, ...] = ()
    total: int = 0
    applied_radius_km: float | None = None
    used_district_fallback: bool = False


class DegradedCardPayload(BaseModel):
    """AI SDK v1 `data-degraded` payload when OpenAI fails or turn budget exhausts."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: str
    message: str
    manual_search_available: bool = True
    suggested_specialty_codes: tuple[str, ...] = ()
    suggested_district: str | None = None


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    limit_name: str | None = None
    retry_after_seconds: int = 0
    remaining_hour: int | None = None
    remaining_day: int | None = None


class DiscoveryTurnResult(BaseModel):
    """Typed result returned by `run_graph_turn` after one LangGraph turn."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    thread_id: str
    safety: SafetyCardPayload
    intake: DiscoveryIntake
    specialties: SpecialtiesCardPayload | None = None
    shortlist: ShortlistCardPayload | None = None
    degraded: DegradedCardPayload | None = None
    assistant_text: str
    trajectory_nodes: tuple[str, ...]
    clarification_turns_used: int = 0
    awaiting_clarification: bool = False
    llm_calls_used: int = 0
    guardrail_passed: bool = True
    guardrail_retried: bool = False
    guardrail_violations: tuple[str, ...] = ()
    ruleset_version: str | None = None
    degraded_reason: str | None = None


class EvalTurnOutput(BaseModel):
    """Deterministic output contract for `run_discovery_turn` (ADR-0005)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    safety_outcome: SafetyOutcomeStr
    structured_intake: DiscoveryIntake
    specialty_codes: tuple[str, ...]
    doctor_ids: tuple[str, ...]
    assistant_text: str
    trajectory_nodes: tuple[str, ...]
    guardrail_retried: bool
    ruleset_version: str | None
    clarification_requested: bool = False
    degraded_reason: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


def merge_intake(previous: DiscoveryIntake | None, update: DiscoveryIntake) -> DiscoveryIntake:
    """Merge a new turn's extracted intake onto previously collected context."""
    if previous is None:
        return update

    merged_symptoms = tuple(dict.fromkeys((*previous.symptoms, *update.symptoms)))
    return DiscoveryIntake(
        age_band=update.age_band if update.age_band != "unknown" else previous.age_band,
        severity=update.severity if update.severity != "unknown" else previous.severity,
        onset=update.onset if update.onset != "unknown" else previous.onset,
        duration_hours=(
            update.duration_hours if update.duration_hours is not None else previous.duration_hours
        ),
        is_pregnant=(
            update.is_pregnant if update.is_pregnant != "unknown" else previous.is_pregnant
        ),
        symptoms=merged_symptoms,
        district=update.district if update.district is not None else previous.district,
        city=update.city if update.city is not None else previous.city,
        day_of_week=update.day_of_week if update.day_of_week is not None else previous.day_of_week,
        verified_only=update.verified_only or previous.verified_only,
    )

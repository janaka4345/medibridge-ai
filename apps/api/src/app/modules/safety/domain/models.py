"""Pure domain models and typed JSON predicate DSL for the safety module."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SafetyOutcome(StrEnum):
    EMERGENCY = "emergency"
    URGENT_SAME_DAY = "urgent_same_day"
    ROUTINE = "routine"


class RulePassScope(StrEnum):
    PASS1_LEXICAL = "pass1_lexical"
    PASS2_STRUCTURED = "pass2_structured"
    BOTH = "both"


class RulesetStatus(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    ACTIVE = "active"
    ARCHIVED = "archived"


class RulesetAuditAction(StrEnum):
    CREATED_DRAFT = "created_draft"
    SUBMITTED_FOR_REVIEW = "submitted_for_review"
    APPROVED = "approved"
    ACTIVATED = "activated"
    ARCHIVED = "archived"
    SEEDED_DEV_DRAFT = "seeded_dev_draft"


class AgeBand(StrEnum):
    INFANT_UNDER_1 = "infant_under_1"
    CHILD_1_TO_12 = "child_1_to_12"
    ADOLESCENT_13_TO_17 = "adolescent_13_to_17"
    ADULT_18_TO_64 = "adult_18_to_64"
    OLDER_ADULT_65_PLUS = "older_adult_65_plus"
    UNKNOWN = "unknown"


class SeverityLevel(StrEnum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"
    UNKNOWN = "unknown"


class OnsetType(StrEnum):
    SUDDEN = "sudden"
    GRADUAL = "gradual"
    UNKNOWN = "unknown"


class PregnancyStatus(StrEnum):
    TRUE = "true"
    FALSE = "false"
    UNKNOWN = "unknown"


class MappingWeight(StrEnum):
    PRIMARY = "primary"
    SECONDARY = "secondary"


IntakeFieldName = Literal[
    "age_band",
    "severity",
    "onset",
    "duration_hours",
    "is_pregnant",
    "symptoms",
]

NumericIntakeFieldName = Literal["duration_hours"]

CopySlotName = Literal[
    "emergency_default",
    "emergency_self_harm",
    "urgent_same_day_banner",
    "prose_guardrail_fallback",
    "unreviewed_dev_notice",
]


class StructuredIntake(BaseModel):
    """Normalized Structured Intake evaluated by Pass 2 of the Safety Gate."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    age_band: AgeBand = AgeBand.UNKNOWN
    severity: SeverityLevel = SeverityLevel.UNKNOWN
    onset: OnsetType = OnsetType.UNKNOWN
    duration_hours: float | None = Field(default=None, ge=0.0)
    is_pregnant: PregnancyStatus = PregnancyStatus.UNKNOWN
    symptoms: tuple[str, ...] = ()

    @field_validator("symptoms", mode="before")
    @classmethod
    def _normalize_symptoms(cls, value: object) -> tuple[str, ...]:
        if value is None:
            return ()
        if isinstance(value, (list, tuple, set)):
            normalized = []
            for item in value:
                cleaned = " ".join(str(item).strip().lower().split())
                if cleaned:
                    normalized.append(cleaned)
            return tuple(dict.fromkeys(normalized))
        raise ValueError("symptoms must be a list or tuple of strings")


class FieldInSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: IntakeFieldName
    values: tuple[str, ...] = Field(min_length=1)

    @field_validator("values", mode="before")
    @classmethod
    def _normalize_values(cls, value: object) -> tuple[str, ...]:
        if isinstance(value, (list, tuple)):
            cleaned = tuple(
                " ".join(str(v).strip().lower().split()) for v in value if str(v).strip()
            )
            if not cleaned:
                raise ValueError("values must contain at least one non-empty value")
            return cleaned
        raise ValueError("values must be a sequence of strings")


class FieldEqSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: IntakeFieldName
    value: str | bool | int | float


class FieldNumericSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field: NumericIntakeFieldName
    value: float = Field(ge=0.0)


class PhraseAnyPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    phrase_any: tuple[str, ...] = Field(min_length=1)

    @field_validator("phrase_any", mode="before")
    @classmethod
    def _normalize_phrases(cls, value: object) -> tuple[str, ...]:
        if isinstance(value, (list, tuple)):
            cleaned = tuple(
                " ".join(str(v).strip().lower().split()) for v in value if str(v).strip()
            )
            if not cleaned:
                raise ValueError("phrase_any must contain at least one non-empty phrase")
            return cleaned
        raise ValueError("phrase_any must be a sequence of strings")


class FieldInPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field_in: FieldInSpec


class FieldEqPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field_eq: FieldEqSpec


class FieldGtePredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field_gte: FieldNumericSpec


class FieldLtePredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    field_lte: FieldNumericSpec


class AllOfPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    all_of: tuple[PredicateNode, ...] = Field(min_length=1)


class AnyOfPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    any_of: tuple[PredicateNode, ...] = Field(min_length=1)


class NotPredicate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    not_: PredicateNode = Field(alias="not")


PredicateNode = (
    PhraseAnyPredicate
    | FieldInPredicate
    | FieldEqPredicate
    | FieldGtePredicate
    | FieldLtePredicate
    | AllOfPredicate
    | AnyOfPredicate
    | NotPredicate
)

AllOfPredicate.model_rebuild()
AnyOfPredicate.model_rebuild()
NotPredicate.model_rebuild()


class RedFlagRule(BaseModel):
    """A single deterministic red-flag rule in a Clinical Ruleset."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule_id: str = Field(min_length=2, max_length=100)
    outcome: Literal[SafetyOutcome.EMERGENCY, SafetyOutcome.URGENT_SAME_DAY]
    applies_to: RulePassScope
    priority: int = Field(ge=1, le=1000)
    clinical_category: str = Field(min_length=2, max_length=100)
    copy_slot: CopySlotName | None = None
    predicate: PredicateNode


class SymptomSpecialtyMapping(BaseModel):
    """Deterministic mapping from normalized symptoms/phrases to a canonical specialty."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    mapping_id: str = Field(min_length=2, max_length=100)
    specialty_code: str = Field(min_length=2, max_length=64)
    specialty_id: UUID | None = None
    weight: MappingWeight = MappingWeight.PRIMARY
    phrases: tuple[str, ...] = Field(min_length=1)
    symptom_tags: tuple[str, ...] = ()

    @field_validator("phrases", "symptom_tags", mode="before")
    @classmethod
    def _normalize_terms(cls, value: object) -> tuple[str, ...]:
        if value is None:
            return ()
        if isinstance(value, (list, tuple)):
            return tuple(" ".join(str(v).strip().lower().split()) for v in value if str(v).strip())
        raise ValueError("terms must be a sequence of strings")


class ClinicalCopySlots(BaseModel):
    """Clinician-owned plain-English Sri Lanka escalation and fallback copy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    emergency_default: str = Field(min_length=10)
    emergency_self_harm: str = Field(min_length=10)
    urgent_same_day_banner: str = Field(min_length=10)
    prose_guardrail_fallback: str = Field(min_length=10)
    unreviewed_dev_notice: str = Field(min_length=10)


class ClinicalRulesetPayload(BaseModel):
    """Immutable versioned Clinical Ruleset bundle validated by Pydantic."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = Field(min_length=1, max_length=64)
    red_flag_rules: tuple[RedFlagRule, ...] = Field(min_length=1)
    symptom_specialty_mappings: tuple[SymptomSpecialtyMapping, ...] = Field(min_length=1)
    clinical_copy: ClinicalCopySlots

    @field_validator("red_flag_rules")
    @classmethod
    def _unique_rule_ids(cls, rules: tuple[RedFlagRule, ...]) -> tuple[RedFlagRule, ...]:
        seen: set[str] = set()
        for rule in rules:
            if rule.rule_id in seen:
                raise ValueError(f"Duplicate rule_id in ClinicalRulesetPayload: {rule.rule_id}")
            seen.add(rule.rule_id)
        return rules

    @field_validator("symptom_specialty_mappings")
    @classmethod
    def _unique_mapping_ids(
        cls, mappings: tuple[SymptomSpecialtyMapping, ...]
    ) -> tuple[SymptomSpecialtyMapping, ...]:
        seen: set[str] = set()
        for mapping in mappings:
            if mapping.mapping_id in seen:
                raise ValueError(
                    f"Duplicate mapping_id in ClinicalRulesetPayload: {mapping.mapping_id}"
                )
            seen.add(mapping.mapping_id)
        return mappings

    def canonical_json(self) -> str:
        return json.dumps(
            self.model_dump(mode="json", by_alias=True),
            sort_keys=True,
            separators=(",", ":"),
        )

    def content_sha256(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class SafetyEvaluationResult:
    outcome: SafetyOutcome
    matched_rule_ids: tuple[str, ...]
    copy_slot: CopySlotName | None
    escalation_copy: str | None
    watermark_unreviewed: bool
    unreviewed_notice: str | None
    ruleset_version: str | None
    fail_closed: bool = False


@dataclass(frozen=True, slots=True)
class SpecialtyMatch:
    specialty_code: str
    specialty_id: UUID | None
    weight: MappingWeight
    matched_mapping_ids: tuple[str, ...]
    boosted_by_demographics: bool = False
    is_fallback: bool = False


@dataclass(frozen=True, slots=True)
class SpecialtyNavigationResult:
    matches: tuple[SpecialtyMatch, ...]
    fallback_included: bool
    uncertainty_note: str


@dataclass(frozen=True, slots=True)
class ProseScanResult:
    passed: bool
    violations: tuple[str, ...]
    fallback_copy: str | None = None


@dataclass(frozen=True, slots=True)
class ClinicalRulesetRecord:
    id: UUID
    version: str
    status: RulesetStatus
    is_active: bool
    content_sha256: str
    payload: ClinicalRulesetPayload
    created_by: UUID | None
    approved_by: UUID | None
    change_summary: str | None
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    approved_at: datetime | None
    activated_at: datetime | None
    archived_at: datetime | None


@dataclass(frozen=True, slots=True)
class ClinicalRulesetAuditEntry:
    id: UUID
    ruleset_id: UUID
    action: RulesetAuditAction
    actor_user_id: UUID | None
    actor_label: str | None
    from_status: RulesetStatus | None
    to_status: RulesetStatus
    reason: str | None
    created_at: datetime

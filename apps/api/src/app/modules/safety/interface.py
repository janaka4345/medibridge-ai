"""Public facade for the safety module (ADR-0001)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import resolve_specialty_codes
from app.modules.safety.domain.errors import (
    DraftModeNotAllowedError,
    DuplicateRulesetVersionError,
    InvalidRulesetTransitionError,
    RulesetNotFoundError,
    RulesetValidationError,
    SafetyDomainError,
    SelfApprovalNotAllowedError,
)
from app.modules.safety.domain.evaluator import (
    HARDCODED_EMERGENCY_FALLBACK_COPY,
    HARDCODED_PROSE_FALLBACK_COPY,
    evaluate_pass1_safety,
    evaluate_pass2_safety,
    map_symptoms_to_specialties,
)
from app.modules.safety.domain.governance import assert_dev_allow_draft_allowed
from app.modules.safety.domain.guardrails import scan_assistant_prose
from app.modules.safety.domain.models import (
    AgeBand,
    ClinicalCopySlots,
    ClinicalRulesetAuditEntry,
    ClinicalRulesetPayload,
    ClinicalRulesetRecord,
    MappingWeight,
    OnsetType,
    PregnancyStatus,
    ProseScanResult,
    RulesetAuditAction,
    RulesetStatus,
    SafetyEvaluationResult,
    SafetyOutcome,
    SeverityLevel,
    SpecialtyMatch,
    SpecialtyNavigationResult,
    StructuredIntake,
)
from app.modules.safety.domain.redactor import redact_pii, sanitize_telemetry_payload
from app.modules.safety.infrastructure.repository import SafetyRulesetRepository
from app.modules.safety.infrastructure.seed_loader import load_dev_seed_ruleset_payload
from app.modules.safety.presentation.routes import router as safety_router
from app.shared.config import Settings, get_settings


def validate_safety_startup_config(settings: Settings) -> None:
    """Fail closed at startup if dev_allow_draft is enabled outside local/dev/test."""
    assert_dev_allow_draft_allowed(settings.app_env, settings.dev_allow_draft)


async def get_active_clinical_ruleset(
    session: AsyncSession,
    *,
    settings: Settings | None = None,
) -> ClinicalRulesetRecord | None:
    """Load the active Clinical Ruleset, failing closed on disallowed draft mode."""
    return await SafetyRulesetRepository(session).get_active_ruleset(
        settings=settings or get_settings()
    )


async def seed_dev_clinical_ruleset(
    session: AsyncSession,
    *,
    settings: Settings | None = None,
) -> tuple[ClinicalRulesetRecord, bool]:
    """Idempotently seed ruleset_v0_1_0_dev.json without overwriting active approved rulesets."""
    return await SafetyRulesetRepository(
        session,
        specialty_resolver=lambda codes: resolve_specialty_codes(session, codes),
    ).seed_dev_ruleset(settings=settings or get_settings())


__all__ = [
    "HARDCODED_EMERGENCY_FALLBACK_COPY",
    "HARDCODED_PROSE_FALLBACK_COPY",
    "AgeBand",
    "ClinicalCopySlots",
    "ClinicalRulesetAuditEntry",
    "ClinicalRulesetPayload",
    "ClinicalRulesetRecord",
    "DraftModeNotAllowedError",
    "DuplicateRulesetVersionError",
    "InvalidRulesetTransitionError",
    "MappingWeight",
    "OnsetType",
    "PregnancyStatus",
    "ProseScanResult",
    "RulesetAuditAction",
    "RulesetNotFoundError",
    "RulesetStatus",
    "RulesetValidationError",
    "SafetyDomainError",
    "SafetyEvaluationResult",
    "SafetyOutcome",
    "SelfApprovalNotAllowedError",
    "SeverityLevel",
    "SpecialtyMatch",
    "SpecialtyNavigationResult",
    "StructuredIntake",
    "evaluate_pass1_safety",
    "evaluate_pass2_safety",
    "get_active_clinical_ruleset",
    "load_dev_seed_ruleset_payload",
    "map_symptoms_to_specialties",
    "redact_pii",
    "safety_router",
    "sanitize_telemetry_payload",
    "scan_assistant_prose",
    "seed_dev_clinical_ruleset",
    "validate_safety_startup_config",
]

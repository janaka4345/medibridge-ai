"""Cross-module facade gateways for discovery (ADR-0001).

Lives at the top-level of `app.modules.discovery` alongside `interface.py` so that
`discovery.domain`, `discovery.application`, and `discovery.infrastructure` remain
strictly decoupled from sibling module presentation layers.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import (
    DoctorSearchFilters,
    ScheduleFreshness,
    resolve_specialty_codes,
    search_doctors,
)
from app.modules.discovery.application.ports import (
    CanonicalSpecialtyOption,
    ProseGuardrailCheck,
)
from app.modules.discovery.domain.models import (
    DiscoveryIntake,
    SafetyCardPayload,
    ShortlistAffiliationPayload,
    ShortlistCardPayload,
    ShortlistDoctorPayload,
    ShortlistSchedulePayload,
    SpecialtiesCardPayload,
    SpecialtyItemPayload,
)
from app.modules.safety.interface import (
    HARDCODED_PROSE_FALLBACK_COPY,
    AgeBand,
    ClinicalRulesetRecord,
    OnsetType,
    PregnancyStatus,
    SafetyEvaluationResult,
    SafetyOutcome,
    SeverityLevel,
    StructuredIntake,
    evaluate_pass1_safety,
    evaluate_pass2_safety,
    map_symptoms_to_specialties,
    redact_pii,
    scan_assistant_prose,
)

# Canonical 19 specialty codes seeded by catalog (Ticket 05)
CANONICAL_SPECIALTY_CODES: tuple[str, ...] = (
    "general_medicine",
    "cardiology",
    "dermatology",
    "paediatrics",
    "obstetrics_gynaecology",
    "orthopaedics",
    "ent",
    "ophthalmology",
    "neurology",
    "gastroenterology",
    "respiratory_medicine",
    "endocrinology",
    "urology",
    "nephrology",
    "psychiatry",
    "rheumatology",
    "oncology",
    "general_surgery",
    "dental_oral_surgery",
)


def _display_name_for_code(code: str) -> str:
    return code.replace("_", " ").title()


def _to_safety_intake(intake: DiscoveryIntake) -> StructuredIntake:
    return StructuredIntake(
        age_band=AgeBand(intake.age_band),
        severity=SeverityLevel(intake.severity),
        onset=OnsetType(intake.onset),
        duration_hours=intake.duration_hours,
        is_pregnant=PregnancyStatus(intake.is_pregnant),
        symptoms=intake.symptoms,
    )


def _to_safety_card(result: SafetyEvaluationResult) -> SafetyCardPayload:
    hotline: str | None = None
    if result.outcome == SafetyOutcome.EMERGENCY:
        hotline = "1926 / 1990" if result.copy_slot == "emergency_self_harm" else "1990"
    elif result.outcome == SafetyOutcome.URGENT_SAME_DAY:
        hotline = "1990"

    return SafetyCardPayload(
        outcome=result.outcome.value,  # type: ignore[arg-type]
        ruleset_version=result.ruleset_version,
        watermark_unreviewed=result.watermark_unreviewed,
        unreviewed_notice=result.unreviewed_notice,
        escalation_copy=result.escalation_copy,
        hotline=hotline,
        allow_continue=result.outcome != SafetyOutcome.EMERGENCY,
        matched_rule_ids=result.matched_rule_ids,
        fail_closed=result.fail_closed,
    )


class SafetyInterfaceGateway:
    """Adapter calling ONLY `app.modules.safety.interface`."""

    def __init__(
        self,
        *,
        ruleset: ClinicalRulesetRecord | None,
        allow_draft: bool = False,
    ) -> None:
        self._ruleset = ruleset
        self._allow_draft = allow_draft

    def evaluate_pass1(self, message: str) -> SafetyCardPayload:
        result = evaluate_pass1_safety(
            message,
            self._ruleset,
            allow_draft=self._allow_draft,
        )
        return _to_safety_card(result)

    def evaluate_pass2(
        self,
        intake: DiscoveryIntake,
        *,
        message: str = "",
    ) -> SafetyCardPayload:
        result = evaluate_pass2_safety(
            _to_safety_intake(intake),
            self._ruleset,
            message=message,
            allow_draft=self._allow_draft,
        )
        return _to_safety_card(result)

    def map_symptoms_to_specialties(
        self,
        intake: DiscoveryIntake,
        *,
        message: str = "",
    ) -> SpecialtiesCardPayload:
        if self._ruleset is None:
            return SpecialtiesCardPayload(
                items=(
                    SpecialtyItemPayload(
                        specialty_code="general_medicine",
                        display_name="General Medicine",
                        weight="secondary",
                        is_fallback=True,
                    ),
                ),
                fallback_included=True,
                uncertainty_note=(
                    "These specialty suggestions are not a medical diagnosis. "
                    "A General Physician (General Medicine) is a safe starting point."
                ),
            )

        nav = map_symptoms_to_specialties(
            _to_safety_intake(intake),
            self._ruleset,
            message=message,
        )
        items = tuple(
            SpecialtyItemPayload(
                specialty_code=m.specialty_code,
                specialty_id=m.specialty_id,
                display_name=_display_name_for_code(m.specialty_code),
                weight=m.weight.value,  # type: ignore[arg-type]
                matched_mapping_ids=m.matched_mapping_ids,
                boosted_by_demographics=m.boosted_by_demographics,
                is_fallback=m.is_fallback,
            )
            for m in nav.matches
        )
        return SpecialtiesCardPayload(
            items=items,
            fallback_included=nav.fallback_included,
            uncertainty_note=nav.uncertainty_note,
        )

    def scan_assistant_prose(
        self,
        prose: str,
        *,
        allowed_doctor_ids: Sequence[UUID | str],
        allowed_doctor_names: Sequence[str],
    ) -> ProseGuardrailCheck:
        fallback_copy = (
            self._ruleset.payload.clinical_copy.prose_guardrail_fallback
            if self._ruleset is not None
            else HARDCODED_PROSE_FALLBACK_COPY
        )
        result = scan_assistant_prose(
            prose,
            allowed_doctor_ids=allowed_doctor_ids,
            allowed_doctor_names=allowed_doctor_names,
            fallback_copy=fallback_copy,
        )
        return ProseGuardrailCheck(
            passed=result.passed,
            violations=result.violations,
            fallback_copy=result.fallback_copy,
        )

    def redact_pii(self, text: str) -> str:
        return redact_pii(text)

    def get_ruleset_version(self) -> str | None:
        return self._ruleset.version if self._ruleset is not None else None


class CatalogInterfaceGateway:
    """Adapter calling ONLY `app.modules.catalog.interface`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_canonical_specialties(self) -> tuple[CanonicalSpecialtyOption, ...]:
        resolved = await resolve_specialty_codes(self._session, CANONICAL_SPECIALTY_CODES)
        options: list[CanonicalSpecialtyOption] = []
        seen: set[str] = set()
        for code in CANONICAL_SPECIALTY_CODES:
            spec = resolved.get(code)
            if spec is not None and spec.code not in seen:
                seen.add(spec.code)
                display_name = spec.name_i18n.get("en") or spec.code.replace("_", " ").title()
                options.append(
                    CanonicalSpecialtyOption(
                        code=spec.code,
                        display_name=display_name,
                        specialty_id=spec.id,
                    )
                )
        return tuple(options)

    async def search_doctors(
        self,
        *,
        specialty_codes: Sequence[str],
        district: str | None = None,
        city: str | None = None,
        day_of_week: int | None = None,
        verified_only: bool = False,
        limit: int = 8,
    ) -> ShortlistCardPayload:
        result = await search_doctors(
            self._session,
            DoctorSearchFilters(
                specialty_codes=tuple(specialty_codes),
                district=district,
                city=city,
                day_of_week=day_of_week,
                verified_only=verified_only,
                limit=limit,
            ),
        )

        doctors: list[ShortlistDoctorPayload] = []
        for hit in result.items:
            doc = hit.doctor
            affiliations: list[ShortlistAffiliationPayload] = []
            for aff in doc.affiliations:
                schedules = tuple(
                    ShortlistSchedulePayload(
                        schedule_id=sched.id,
                        day_of_week=sched.day_of_week,
                        start_time=sched.start_time.strftime("%H:%M"),
                        end_time=sched.end_time.strftime("%H:%M") if sched.end_time else None,
                        fee_min_lkr=sched.fee_min_lkr,
                        fee_max_lkr=sched.fee_max_lkr,
                        booking_url=sched.booking_url,
                        source_url=sched.source_url,
                        last_observed_at=sched.last_observed_at.isoformat(),
                        freshness=sched.freshness.value,  # type: ignore[arg-type]
                        is_stale=sched.freshness == ScheduleFreshness.STALE,
                    )
                    for sched in aff.schedules
                )
                affiliations.append(
                    ShortlistAffiliationPayload(
                        hospital_id=aff.hospital.id,
                        hospital_name=aff.hospital.name_i18n.get("en") or "Hospital",
                        branch_name=aff.hospital.branch_name,
                        city=aff.hospital.city,
                        district=aff.hospital.district,
                        distance_km=aff.distance_km,
                        booking_url=aff.booking_url or aff.hospital.default_booking_url,
                        source_label=aff.source_label,
                        schedules=schedules,
                        schedule_notice=aff.schedule_notice,
                    )
                )

            doctors.append(
                ShortlistDoctorPayload(
                    doctor_id=doc.id,
                    canonical_name=doc.canonical_name,
                    title=doc.title,
                    qualifications_text=doc.qualifications_text,
                    verification_status=doc.effective_verification_status.value,
                    verification_badge_label=doc.verification_badge_label,
                    specialty_codes=tuple(link.specialty.code for link in doc.specialties),
                    nearest_distance_km=hit.nearest_distance_km,
                    affiliations=tuple(affiliations),
                )
            )

        return ShortlistCardPayload(
            doctors=tuple(doctors),
            total=result.total,
            applied_radius_km=result.applied_radius_km,
            used_district_fallback=result.used_district_fallback,
        )

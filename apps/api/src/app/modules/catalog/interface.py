"""Public facade for the catalog module (ADR-0001)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.domain.models import (
    CatalogEntityType,
    CatalogRevision,
    CatalogRevisionAction,
    DoctorDuplicateCandidate,
    DoctorHospitalAffiliation,
    DoctorIngestionMatch,
    DoctorProfile,
    DoctorSearchFilters,
    DoctorSearchHit,
    DoctorSearchResult,
    DoctorSpecialtyLink,
    Hospital,
    PublicationStatus,
    PublishedSchedule,
    ScheduleFreshness,
    SlmcRegisterType,
    Specialty,
    SpecialtyAlias,
    VerificationMethod,
    VerificationStatus,
)
from app.modules.catalog.infrastructure.e2e_seed import (
    DOCTOR_ANOMA_ID,
    DOCTOR_DILSHAN_ID,
    DOCTOR_KASUN_ID,
    DOCTOR_NIMALI_ID,
    DOCTOR_RUWAN_ID,
    HOSPITAL_ASIRI_CENTRAL_ID,
    HOSPITAL_ASIRI_KANDY_ID,
    HOSPITAL_DURDANS_ID,
    HOSPITAL_NINEWELLS_ID,
    seed_e2e_catalog_fixtures,
)
from app.modules.catalog.infrastructure.full_seed import seed_full_catalog_fixtures
from app.modules.catalog.infrastructure.repository import CatalogRepository
from app.modules.catalog.presentation.routes import router as catalog_router


async def search_doctors(
    session: AsyncSession,
    filters: DoctorSearchFilters,
    *,
    now: datetime | None = None,
) -> DoctorSearchResult:
    """Deterministic doctor catalog search with PostGIS proximity and freshness rules."""
    return await CatalogRepository(session).search_doctors(filters, now=now)


async def resolve_specialty_codes(
    session: AsyncSession,
    codes_or_aliases: Sequence[str],
) -> dict[str, Specialty]:
    """Resolve canonical specialty codes or aliases into active Specialty records."""
    return await CatalogRepository(session).resolve_specialty_codes(codes_or_aliases)


async def get_doctors_by_ids(
    session: AsyncSession,
    doctor_ids: Sequence[UUID],
    *,
    now: datetime | None = None,
) -> list[DoctorProfile]:
    """Hydrate active, non-suppressed doctor profiles strictly by database UUID."""
    return await CatalogRepository(session).get_doctors_by_ids(doctor_ids, now=now)


async def seed_canonical_specialties_and_aliases(session: AsyncSession) -> tuple[int, int]:
    """Idempotently seed the 19 canonical specialties and starter aliases."""
    return await CatalogRepository(session).seed_canonical_specialties_and_aliases()


async def is_doctor_suppressed_opt_out(
    session: AsyncSession,
    *,
    canonical_name: str,
    slmc_number: str | None = None,
) -> bool:
    """Check whether a doctor matches a PDPA opt-out suppression tombstone."""
    return await CatalogRepository(session).is_doctor_suppressed_opt_out(
        canonical_name=canonical_name,
        slmc_number=slmc_number,
    )


async def match_doctor_for_ingestion(
    session: AsyncSession,
    *,
    source_id: UUID,
    external_source_key: str,
    canonical_name: str,
    slmc_number: str | None = None,
    trgm_threshold: float = 0.45,
) -> DoctorIngestionMatch:
    """Run 3-step doctor dedup: slmc_number -> (source_id, external_source_key) -> pg_trgm."""
    return await CatalogRepository(session).match_doctor_for_ingestion(
        source_id=source_id,
        external_source_key=external_source_key,
        canonical_name=canonical_name,
        slmc_number=slmc_number,
        trgm_threshold=trgm_threshold,
    )


async def find_hospital_for_ingestion(
    session: AsyncSession,
    *,
    hospital_name: str,
    branch_name: str | None = None,
) -> Hospital | None:
    """Find an existing Hospital record by English name and optional branch name."""
    return await CatalogRepository(session).find_hospital_for_ingestion(
        hospital_name=hospital_name,
        branch_name=branch_name,
    )


async def touch_doctor_observation_heartbeat(
    session: AsyncSession,
    *,
    doctor_id: UUID,
    source_id: UUID,
    hospital_name: str | None,
    observed_at: datetime,
) -> int:
    """Refresh last_observed_at on matching active affiliations for a zero-diff re-observation."""
    return await CatalogRepository(session).touch_doctor_observation_heartbeat(
        doctor_id=doctor_id,
        source_id=source_id,
        hospital_name=hospital_name,
        observed_at=observed_at,
    )


async def apply_approved_doctor_staged_change(
    session: AsyncSession,
    *,
    actor_user_id: UUID,
    source_id: UUID,
    source_label: str,
    external_source_key: str,
    source_url: str,
    matched_doctor_id: UUID | None,
    canonical_name: str,
    title: str | None,
    qualifications_text: str | None,
    photo_url: str | None,
    slmc_number: str | None,
    specialty_codes: Sequence[str],
    hospital_name: str | None,
    branch_name: str | None,
    booking_url: str | None,
    observed_at: datetime,
    reason: str,
) -> DoctorProfile:
    """Create or update a doctor profile from an approved Staged Change with catalog_revisions."""
    return await CatalogRepository(session).apply_approved_doctor_staged_change(
        actor_user_id=actor_user_id,
        source_id=source_id,
        source_label=source_label,
        external_source_key=external_source_key,
        source_url=source_url,
        matched_doctor_id=matched_doctor_id,
        canonical_name=canonical_name,
        title=title,
        qualifications_text=qualifications_text,
        photo_url=photo_url,
        slmc_number=slmc_number,
        specialty_codes=specialty_codes,
        hospital_name=hospital_name,
        branch_name=branch_name,
        booking_url=booking_url,
        observed_at=observed_at,
        reason=reason,
    )


async def apply_merged_doctor_staged_change(
    session: AsyncSession,
    *,
    actor_user_id: UUID,
    target_doctor_id: UUID,
    source_id: UUID,
    source_label: str,
    external_source_key: str,
    source_url: str,
    title: str | None,
    qualifications_text: str | None,
    photo_url: str | None,
    slmc_number: str | None,
    specialty_codes: Sequence[str],
    hospital_name: str | None,
    branch_name: str | None,
    booking_url: str | None,
    observed_at: datetime,
    reason: str,
) -> DoctorProfile:
    """Merge an approved duplicate Staged Change into an existing doctor with catalog_revisions."""
    return await CatalogRepository(session).apply_merged_doctor_staged_change(
        actor_user_id=actor_user_id,
        target_doctor_id=target_doctor_id,
        source_id=source_id,
        source_label=source_label,
        external_source_key=external_source_key,
        source_url=source_url,
        title=title,
        qualifications_text=qualifications_text,
        photo_url=photo_url,
        slmc_number=slmc_number,
        specialty_codes=specialty_codes,
        hospital_name=hospital_name,
        branch_name=branch_name,
        booking_url=booking_url,
        observed_at=observed_at,
        reason=reason,
    )


async def apply_approved_hospital_staged_change(
    session: AsyncSession,
    *,
    actor_user_id: UUID,
    matched_hospital_id: UUID | None,
    hospital_name: str,
    branch_name: str | None,
    address: str | None,
    city: str | None,
    district: str | None,
    phone: str | None,
    website_url: str | None,
    default_booking_url: str | None,
    reason: str,
) -> Hospital:
    """Create or update a hospital from an approved Staged Change with catalog_revisions."""
    return await CatalogRepository(session).apply_approved_hospital_staged_change(
        actor_user_id=actor_user_id,
        matched_hospital_id=matched_hospital_id,
        hospital_name=hospital_name,
        branch_name=branch_name,
        address=address,
        city=city,
        district=district,
        phone=phone,
        website_url=website_url,
        default_booking_url=default_booking_url,
        reason=reason,
    )


async def create_specialty_alias_for_ingestion(
    session: AsyncSession,
    *,
    actor_user_id: UUID,
    specialty_code: str,
    alias: str,
    source_hint: str | None,
    reason: str,
) -> SpecialtyAlias:
    """Persist a new specialty alias from the admin staged-change review workflow."""
    return await CatalogRepository(session).create_specialty_alias(
        specialty_code=specialty_code,
        alias=alias,
        source_hint=source_hint,
        actor_user_id=actor_user_id,
        reason=reason,
    )


async def list_catalog_revisions(
    session: AsyncSession,
    *,
    entity_type: CatalogEntityType | None = None,
    entity_id: UUID | None = None,
    limit: int = 50,
) -> list[CatalogRevision]:
    """List immutable catalog audit revisions."""
    return await CatalogRepository(session).list_revisions(
        entity_type=entity_type,
        entity_id=entity_id,
        limit=limit,
    )


__all__ = [
    "DOCTOR_ANOMA_ID",
    "DOCTOR_DILSHAN_ID",
    "DOCTOR_KASUN_ID",
    "DOCTOR_NIMALI_ID",
    "DOCTOR_RUWAN_ID",
    "HOSPITAL_ASIRI_CENTRAL_ID",
    "HOSPITAL_ASIRI_KANDY_ID",
    "HOSPITAL_DURDANS_ID",
    "HOSPITAL_NINEWELLS_ID",
    "CatalogEntityType",
    "CatalogRevision",
    "CatalogRevisionAction",
    "DoctorDuplicateCandidate",
    "DoctorHospitalAffiliation",
    "DoctorIngestionMatch",
    "DoctorProfile",
    "DoctorSearchFilters",
    "DoctorSearchHit",
    "DoctorSearchResult",
    "DoctorSpecialtyLink",
    "Hospital",
    "PublicationStatus",
    "PublishedSchedule",
    "ScheduleFreshness",
    "SlmcRegisterType",
    "Specialty",
    "SpecialtyAlias",
    "VerificationMethod",
    "VerificationStatus",
    "apply_approved_doctor_staged_change",
    "apply_approved_hospital_staged_change",
    "apply_merged_doctor_staged_change",
    "catalog_router",
    "create_specialty_alias_for_ingestion",
    "find_hospital_for_ingestion",
    "get_doctors_by_ids",
    "is_doctor_suppressed_opt_out",
    "list_catalog_revisions",
    "match_doctor_for_ingestion",
    "resolve_specialty_codes",
    "search_doctors",
    "seed_canonical_specialties_and_aliases",
    "seed_e2e_catalog_fixtures",
    "seed_full_catalog_fixtures",
    "touch_doctor_observation_heartbeat",
]

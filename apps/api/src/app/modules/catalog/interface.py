"""Public facade for the catalog module (ADR-0001)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.domain.models import (
    CatalogEntityType,
    CatalogRevision,
    CatalogRevisionAction,
    DoctorHospitalAffiliation,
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
    "DoctorHospitalAffiliation",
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
    "catalog_router",
    "get_doctors_by_ids",
    "resolve_specialty_codes",
    "search_doctors",
    "seed_canonical_specialties_and_aliases",
    "seed_e2e_catalog_fixtures",
]

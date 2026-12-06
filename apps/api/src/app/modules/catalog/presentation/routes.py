from datetime import datetime, time
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.domain.errors import (
    AffiliationNotFoundError,
    CatalogDomainError,
    DoctorNotFoundError,
    DuplicateCatalogRecordError,
    HospitalNotFoundError,
    InvalidCatalogStateError,
    ScheduleNotFoundError,
    SpecialtyNotFoundError,
)
from app.modules.catalog.domain.models import (
    CatalogEntityType,
    CatalogRevision,
    CatalogRevisionAction,
    DoctorHospitalAffiliation,
    DoctorProfile,
    DoctorSearchFilters,
    DoctorSearchHit,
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
from app.modules.catalog.infrastructure.repository import CatalogRepository
from app.modules.identity.interface import IdentityUser, Role, require_roles
from app.shared.db.session import get_async_db
from app.shared.exceptions import AppError, ConflictError, NotFoundError

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


def get_catalog_repository(
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> CatalogRepository:
    return CatalogRepository(db)


def _translate_domain_error(exc: CatalogDomainError) -> AppError:
    if isinstance(
        exc,
        (
            SpecialtyNotFoundError,
            HospitalNotFoundError,
            DoctorNotFoundError,
            AffiliationNotFoundError,
            ScheduleNotFoundError,
        ),
    ):
        return NotFoundError(str(exc))
    if isinstance(exc, DuplicateCatalogRecordError):
        return ConflictError(str(exc))
    if isinstance(exc, InvalidCatalogStateError):
        return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)
    return AppError(str(exc), status_code=status.HTTP_400_BAD_REQUEST)


# ------------------------------------------------------------------
# Response Schemas (camelCase JSON)
# ------------------------------------------------------------------


class SpecialtyResponse(BaseModel):
    id: UUID
    code: str
    nameI18n: dict[str, str | None]
    isActive: bool


class SpecialtyAliasResponse(BaseModel):
    id: UUID
    specialtyId: UUID
    specialtyCode: str
    alias: str
    normalizedAlias: str
    sourceHint: str | None


class HospitalResponse(BaseModel):
    id: UUID
    nameI18n: dict[str, str | None]
    branchName: str | None
    address: str | None
    city: str | None
    district: str | None
    province: str | None
    latitude: float | None
    longitude: float | None
    phone: str | None
    websiteUrl: str | None
    defaultBookingUrl: str | None
    isActive: bool


class PublishedScheduleResponse(BaseModel):
    id: UUID
    doctorHospitalId: UUID
    dayOfWeek: int
    startTime: time
    endTime: time | None
    feeMinLkr: int | None
    feeMaxLkr: int | None
    bookingUrl: str | None
    sourceId: UUID | None
    sourceUrl: str | None
    lastObservedAt: datetime
    freshness: ScheduleFreshness
    freshnessLabel: str | None
    isActive: bool


class DoctorAffiliationResponse(BaseModel):
    id: UUID
    doctorId: UUID
    hospital: HospitalResponse
    bookingUrl: str | None
    consultationNotes: str | None
    sourceId: UUID | None
    sourceLabel: str | None
    sourceUrl: str | None
    lastObservedAt: datetime
    isActive: bool
    schedules: list[PublishedScheduleResponse]
    distanceKm: float | None
    scheduleNotice: str | None


class DoctorSpecialtyLinkResponse(BaseModel):
    specialty: SpecialtyResponse
    isPrimary: bool


class DoctorProfileResponse(BaseModel):
    id: UUID
    canonicalName: str
    normalizedName: str
    title: str | None
    qualificationsText: str | None
    photoUrl: str | None
    slmcNumber: str | None
    slmcRegisterType: SlmcRegisterType | None
    verificationStatus: VerificationStatus
    effectiveVerificationStatus: VerificationStatus
    verificationBadgeLabel: str
    verifiedAt: datetime | None
    verifiedByUserId: UUID | None
    verificationMethod: VerificationMethod | None
    verificationExpiresAt: datetime | None
    publicationStatus: PublicationStatus
    mergedIntoDoctorId: UUID | None
    specialties: list[DoctorSpecialtyLinkResponse]
    affiliations: list[DoctorAffiliationResponse]


class DoctorSearchHitResponse(BaseModel):
    doctor: DoctorProfileResponse
    nearestDistanceKm: float | None
    matchedPrimarySpecialty: bool
    bestScheduleFreshness: ScheduleFreshness | None


class DoctorSearchResponse(BaseModel):
    items: list[DoctorSearchHitResponse]
    total: int
    appliedRadiusKm: float | None
    usedDistrictFallback: bool


class CatalogRevisionResponse(BaseModel):
    id: UUID
    entityType: CatalogEntityType
    entityId: UUID
    action: CatalogRevisionAction
    beforeSnapshot: dict[str, Any] | None
    afterSnapshot: dict[str, Any] | None
    actorUserId: UUID | None
    reason: str
    createdAt: datetime


# ------------------------------------------------------------------
# Request Schemas
# ------------------------------------------------------------------


class CreateHospitalRequest(BaseModel):
    nameI18n: dict[str, str | None]
    branchName: str | None = None
    address: str | None = None
    city: str | None = None
    district: str | None = None
    province: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    phone: str | None = None
    websiteUrl: str | None = None
    defaultBookingUrl: str | None = None
    reason: str = Field(default="Catalog admin hospital create", min_length=3, max_length=500)


class UpdateHospitalRequest(BaseModel):
    nameI18n: dict[str, str | None] | None = None
    branchName: str | None = None
    address: str | None = None
    city: str | None = None
    district: str | None = None
    province: str | None = None
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    phone: str | None = None
    websiteUrl: str | None = None
    defaultBookingUrl: str | None = None
    isActive: bool | None = None
    reason: str = Field(default="Catalog admin hospital update", min_length=3, max_length=500)


class DoctorSpecialtyAssignmentInput(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    isPrimary: bool = False


class CreateDoctorRequest(BaseModel):
    canonicalName: str = Field(min_length=2, max_length=255)
    title: str | None = None
    qualificationsText: str | None = None
    photoUrl: str | None = None
    slmcNumber: str | None = None
    slmcRegisterType: SlmcRegisterType | None = None
    verificationStatus: VerificationStatus = VerificationStatus.UNVERIFIED_SOURCED
    publicationStatus: PublicationStatus = PublicationStatus.ACTIVE
    specialties: list[DoctorSpecialtyAssignmentInput] = Field(default_factory=list)
    reason: str = Field(default="Catalog admin doctor create", min_length=3, max_length=500)


class UpdateDoctorRequest(BaseModel):
    canonicalName: str | None = Field(default=None, min_length=2, max_length=255)
    title: str | None = None
    qualificationsText: str | None = None
    photoUrl: str | None = None
    slmcNumber: str | None = None
    slmcRegisterType: SlmcRegisterType | None = None
    publicationStatus: PublicationStatus | None = None
    specialties: list[DoctorSpecialtyAssignmentInput] | None = None
    reason: str = Field(default="Catalog admin doctor update", min_length=3, max_length=500)


class VerifyDoctorRequest(BaseModel):
    slmcNumber: str = Field(min_length=2, max_length=64)
    slmcRegisterType: SlmcRegisterType
    verificationMethod: VerificationMethod = VerificationMethod.MANUAL_SLMC_LOOKUP
    verificationExpiresAt: datetime | None = None
    reason: str = Field(default="SLMC verification completed", min_length=3, max_length=500)


class MergeDoctorRequest(BaseModel):
    survivingDoctorId: UUID
    reason: str = Field(min_length=3, max_length=500)


class SuppressDoctorRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class UpsertAffiliationRequest(BaseModel):
    hospitalId: UUID
    bookingUrl: str | None = None
    consultationNotes: str | None = None
    sourceId: UUID | None = None
    sourceLabel: str | None = None
    sourceUrl: str | None = None
    lastObservedAt: datetime | None = None
    isActive: bool = True
    reason: str = Field(default="Catalog admin affiliation upsert", min_length=3, max_length=500)


class CreateScheduleRequest(BaseModel):
    dayOfWeek: int = Field(ge=0, le=6)
    startTime: time
    endTime: time | None = None
    feeMinLkr: int | None = Field(default=None, ge=0)
    feeMaxLkr: int | None = Field(default=None, ge=0)
    bookingUrl: str | None = None
    sourceId: UUID | None = None
    sourceUrl: str | None = None
    lastObservedAt: datetime | None = None
    reason: str = Field(default="Catalog admin schedule create", min_length=3, max_length=500)


class UpdateScheduleRequest(BaseModel):
    dayOfWeek: int | None = Field(default=None, ge=0, le=6)
    startTime: time | None = None
    endTime: time | None = None
    feeMinLkr: int | None = Field(default=None, ge=0)
    feeMaxLkr: int | None = Field(default=None, ge=0)
    bookingUrl: str | None = None
    lastObservedAt: datetime | None = None
    isActive: bool | None = None
    reason: str = Field(default="Catalog admin schedule update", min_length=3, max_length=500)


class CreateSpecialtyRequest(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9_]+$")
    nameI18n: dict[str, str | None]
    reason: str = Field(default="Catalog admin specialty create", min_length=3, max_length=500)


class CreateSpecialtyAliasRequest(BaseModel):
    specialtyCode: str = Field(min_length=1, max_length=64)
    alias: str = Field(min_length=1, max_length=160)
    sourceHint: str | None = None
    reason: str = Field(default="Catalog admin specialty alias", min_length=3, max_length=500)


# ------------------------------------------------------------------
# Serializers
# ------------------------------------------------------------------


def _serialize_specialty(spec: Specialty) -> SpecialtyResponse:
    return SpecialtyResponse(
        id=spec.id,
        code=spec.code,
        nameI18n=spec.name_i18n,
        isActive=spec.is_active,
    )


def _serialize_alias(alias: SpecialtyAlias) -> SpecialtyAliasResponse:
    return SpecialtyAliasResponse(
        id=alias.id,
        specialtyId=alias.specialty_id,
        specialtyCode=alias.specialty_code,
        alias=alias.alias,
        normalizedAlias=alias.normalized_alias,
        sourceHint=alias.source_hint,
    )


def _serialize_hospital(hosp: Hospital) -> HospitalResponse:
    return HospitalResponse(
        id=hosp.id,
        nameI18n=hosp.name_i18n,
        branchName=hosp.branch_name,
        address=hosp.address,
        city=hosp.city,
        district=hosp.district,
        province=hosp.province,
        latitude=hosp.latitude,
        longitude=hosp.longitude,
        phone=hosp.phone,
        websiteUrl=hosp.website_url,
        defaultBookingUrl=hosp.default_booking_url,
        isActive=hosp.is_active,
    )


def _serialize_schedule(sched: PublishedSchedule) -> PublishedScheduleResponse:
    return PublishedScheduleResponse(
        id=sched.id,
        doctorHospitalId=sched.doctor_hospital_id,
        dayOfWeek=sched.day_of_week,
        startTime=sched.start_time,
        endTime=sched.end_time,
        feeMinLkr=sched.fee_min_lkr,
        feeMaxLkr=sched.fee_max_lkr,
        bookingUrl=sched.booking_url,
        sourceId=sched.source_id,
        sourceUrl=sched.source_url,
        lastObservedAt=sched.last_observed_at,
        freshness=sched.freshness,
        freshnessLabel=sched.freshness_label,
        isActive=sched.is_active,
    )


def _serialize_affiliation(aff: DoctorHospitalAffiliation) -> DoctorAffiliationResponse:
    return DoctorAffiliationResponse(
        id=aff.id,
        doctorId=aff.doctor_id,
        hospital=_serialize_hospital(aff.hospital),
        bookingUrl=aff.booking_url,
        consultationNotes=aff.consultation_notes,
        sourceId=aff.source_id,
        sourceLabel=aff.source_label,
        sourceUrl=aff.source_url,
        lastObservedAt=aff.last_observed_at,
        isActive=aff.is_active,
        schedules=[_serialize_schedule(s) for s in aff.schedules],
        distanceKm=aff.distance_km,
        scheduleNotice=aff.schedule_notice,
    )


def _serialize_doctor(profile: DoctorProfile) -> DoctorProfileResponse:
    return DoctorProfileResponse(
        id=profile.id,
        canonicalName=profile.canonical_name,
        normalizedName=profile.normalized_name,
        title=profile.title,
        qualificationsText=profile.qualifications_text,
        photoUrl=profile.photo_url,
        slmcNumber=profile.slmc_number,
        slmcRegisterType=profile.slmc_register_type,
        verificationStatus=profile.verification_status,
        effectiveVerificationStatus=profile.effective_verification_status,
        verificationBadgeLabel=profile.verification_badge_label,
        verifiedAt=profile.verified_at,
        verifiedByUserId=profile.verified_by_user_id,
        verificationMethod=profile.verification_method,
        verificationExpiresAt=profile.verification_expires_at,
        publicationStatus=profile.publication_status,
        mergedIntoDoctorId=profile.merged_into_doctor_id,
        specialties=[
            DoctorSpecialtyLinkResponse(
                specialty=_serialize_specialty(link.specialty),
                isPrimary=link.is_primary,
            )
            for link in profile.specialties
        ],
        affiliations=[_serialize_affiliation(aff) for aff in profile.affiliations],
    )


def _serialize_hit(hit: DoctorSearchHit) -> DoctorSearchHitResponse:
    return DoctorSearchHitResponse(
        doctor=_serialize_doctor(hit.doctor),
        nearestDistanceKm=hit.nearest_distance_km,
        matchedPrimarySpecialty=hit.matched_primary_specialty,
        bestScheduleFreshness=hit.best_schedule_freshness,
    )


def _serialize_revision(rev: CatalogRevision) -> CatalogRevisionResponse:
    return CatalogRevisionResponse(
        id=rev.id,
        entityType=rev.entity_type,
        entityId=rev.entity_id,
        action=rev.action,
        beforeSnapshot=rev.before_snapshot,
        afterSnapshot=rev.after_snapshot,
        actorUserId=rev.actor_user_id,
        reason=rev.reason,
        createdAt=rev.created_at,
    )


# ------------------------------------------------------------------
# Public Read-Only Directory Endpoints
# ------------------------------------------------------------------


@router.get("/specialties", response_model=list[SpecialtyResponse])
async def list_specialties(
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> list[SpecialtyResponse]:
    specs = await repo.list_specialties(active_only=True)
    return [_serialize_specialty(spec) for spec in specs]


@router.get("/hospitals", response_model=list[HospitalResponse])
async def list_hospitals(
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    district: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
) -> list[HospitalResponse]:
    hospitals = await repo.list_hospitals(district=district, city=city, active_only=True)
    return [_serialize_hospital(h) for h in hospitals]


@router.get("/doctors", response_model=DoctorSearchResponse)
async def search_doctors_endpoint(
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    specialty: Annotated[list[str] | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    lat: Annotated[float | None, Query(ge=-90.0, le=90.0)] = None,
    lng: Annotated[float | None, Query(ge=-180.0, le=180.0)] = None,
    radiusKm: Annotated[float, Query(gt=0.0, le=500.0)] = 15.0,
    district: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
    hospitalId: Annotated[UUID | None, Query()] = None,
    dayOfWeek: Annotated[int | None, Query(ge=0, le=6)] = None,
    verifiedOnly: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DoctorSearchResponse:
    if (lat is None) != (lng is None):
        raise AppError(
            "Both lat and lng query parameters must be provided together",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    filters = DoctorSearchFilters(
        specialty_codes=tuple(specialty or ()),
        query=q,
        latitude=lat,
        longitude=lng,
        radius_km=radiusKm,
        district=district,
        city=city,
        hospital_id=hospitalId,
        day_of_week=dayOfWeek,
        verified_only=verifiedOnly,
        limit=limit,
        offset=offset,
    )
    result = await repo.search_doctors(filters)
    return DoctorSearchResponse(
        items=[_serialize_hit(hit) for hit in result.items],
        total=result.total,
        appliedRadiusKm=result.applied_radius_km,
        usedDistrictFallback=result.used_district_fallback,
    )


@router.get("/doctors/{doctor_id}", response_model=DoctorProfileResponse)
async def get_doctor_detail(
    doctor_id: UUID,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    profile = await repo.get_doctor_by_id(doctor_id)
    if profile is None:
        raise NotFoundError(f"Doctor '{doctor_id}' not found")
    return _serialize_doctor(profile)


# ------------------------------------------------------------------
# Catalog Administrator Endpoints
# ------------------------------------------------------------------


CatalogAdminUser = Annotated[
    IdentityUser,
    Depends(require_roles(Role.CATALOG_ADMINISTRATOR)),
]


@router.get("/admin/doctors", response_model=list[DoctorProfileResponse])
async def admin_list_doctors(
    _actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    q: Annotated[str | None, Query()] = None,
    publicationStatus: Annotated[PublicationStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[DoctorProfileResponse]:
    profiles = await repo.list_doctors_for_admin(
        query=q,
        publication_status=publicationStatus,
        limit=limit,
        offset=offset,
    )
    return [_serialize_doctor(p) for p in profiles]


@router.get("/admin/hospitals", response_model=list[HospitalResponse])
async def admin_list_hospitals(
    _actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    district: Annotated[str | None, Query()] = None,
    city: Annotated[str | None, Query()] = None,
) -> list[HospitalResponse]:
    hospitals = await repo.list_hospitals(district=district, city=city, active_only=False)
    return [_serialize_hospital(h) for h in hospitals]


@router.get("/admin/specialty-aliases", response_model=list[SpecialtyAliasResponse])
async def admin_list_specialty_aliases(
    _actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    specialtyCode: Annotated[str | None, Query()] = None,
) -> list[SpecialtyAliasResponse]:
    aliases = await repo.list_specialty_aliases(specialty_code=specialtyCode)
    return [_serialize_alias(a) for a in aliases]


@router.post(
    "/admin/hospitals",
    response_model=HospitalResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_hospital(
    body: CreateHospitalRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> HospitalResponse:
    try:
        hospital = await repo.create_hospital(
            name_i18n=body.nameI18n,
            branch_name=body.branchName,
            address=body.address,
            city=body.city,
            district=body.district,
            province=body.province,
            latitude=body.latitude,
            longitude=body.longitude,
            phone=body.phone,
            website_url=body.websiteUrl,
            default_booking_url=body.defaultBookingUrl,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_hospital(hospital)


@router.patch("/admin/hospitals/{hospital_id}", response_model=HospitalResponse)
async def admin_update_hospital(
    hospital_id: UUID,
    body: UpdateHospitalRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> HospitalResponse:
    raw = body.model_dump(exclude_unset=True)
    reason = raw.pop("reason", body.reason)
    field_map = {
        "nameI18n": "name_i18n",
        "branchName": "branch_name",
        "address": "address",
        "city": "city",
        "district": "district",
        "province": "province",
        "latitude": "latitude",
        "longitude": "longitude",
        "phone": "phone",
        "websiteUrl": "website_url",
        "defaultBookingUrl": "default_booking_url",
        "isActive": "is_active",
    }
    updates = {field_map[k]: v for k, v in raw.items() if k in field_map}
    try:
        hospital = await repo.update_hospital(
            hospital_id,
            updates=updates,
            actor_user_id=actor.id,
            reason=reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_hospital(hospital)


@router.post(
    "/admin/doctors",
    response_model=DoctorProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_doctor(
    body: CreateDoctorRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    try:
        profile = await repo.create_doctor(
            canonical_name=body.canonicalName,
            title=body.title,
            qualifications_text=body.qualificationsText,
            photo_url=body.photoUrl,
            slmc_number=body.slmcNumber,
            slmc_register_type=body.slmcRegisterType,
            verification_status=body.verificationStatus,
            publication_status=body.publicationStatus,
            specialty_codes=[(s.code, s.isPrimary) for s in body.specialties],
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_doctor(profile)


@router.patch("/admin/doctors/{doctor_id}", response_model=DoctorProfileResponse)
async def admin_update_doctor(
    doctor_id: UUID,
    body: UpdateDoctorRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    raw = body.model_dump(exclude_unset=True)
    reason = raw.pop("reason", body.reason)
    specialties_arg = (
        [(s.code, s.isPrimary) for s in body.specialties] if body.specialties is not None else None
    )
    raw.pop("specialties", None)
    field_map = {
        "canonicalName": "canonical_name",
        "title": "title",
        "qualificationsText": "qualifications_text",
        "photoUrl": "photo_url",
        "slmcNumber": "slmc_number",
        "slmcRegisterType": "slmc_register_type",
        "publicationStatus": "publication_status",
    }
    updates = {field_map[k]: v for k, v in raw.items() if k in field_map}
    try:
        profile = await repo.update_doctor(
            doctor_id,
            updates=updates,
            specialty_codes=specialties_arg,
            actor_user_id=actor.id,
            reason=reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_doctor(profile)


@router.post("/admin/doctors/{doctor_id}/verify", response_model=DoctorProfileResponse)
async def admin_verify_doctor(
    doctor_id: UUID,
    body: VerifyDoctorRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    try:
        profile = await repo.verify_doctor(
            doctor_id,
            slmc_number=body.slmcNumber,
            slmc_register_type=body.slmcRegisterType,
            verification_method=body.verificationMethod,
            actor_user_id=actor.id,
            reason=body.reason,
            verification_expires_at=body.verificationExpiresAt,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_doctor(profile)


@router.post("/admin/doctors/{doctor_id}/merge", response_model=DoctorProfileResponse)
async def admin_merge_doctor(
    doctor_id: UUID,
    body: MergeDoctorRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    try:
        profile = await repo.merge_doctor(
            doctor_id,
            surviving_doctor_id=body.survivingDoctorId,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_doctor(profile)


@router.post("/admin/doctors/{doctor_id}/suppress-opt-out", response_model=DoctorProfileResponse)
async def admin_suppress_doctor_opt_out(
    doctor_id: UUID,
    body: SuppressDoctorRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorProfileResponse:
    try:
        profile = await repo.suppress_doctor_opt_out(
            doctor_id,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_doctor(profile)


@router.post(
    "/admin/doctors/{doctor_id}/affiliations",
    response_model=DoctorAffiliationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_upsert_affiliation(
    doctor_id: UUID,
    body: UpsertAffiliationRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> DoctorAffiliationResponse:
    try:
        affiliation = await repo.upsert_doctor_hospital(
            doctor_id=doctor_id,
            hospital_id=body.hospitalId,
            booking_url=body.bookingUrl,
            consultation_notes=body.consultationNotes,
            source_id=body.sourceId,
            source_label=body.sourceLabel,
            source_url=body.sourceUrl,
            last_observed_at=body.lastObservedAt,
            is_active=body.isActive,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_affiliation(affiliation)


@router.post(
    "/admin/affiliations/{affiliation_id}/schedules",
    response_model=PublishedScheduleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_schedule(
    affiliation_id: UUID,
    body: CreateScheduleRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> PublishedScheduleResponse:
    try:
        schedule = await repo.create_published_schedule(
            doctor_hospital_id=affiliation_id,
            day_of_week=body.dayOfWeek,
            start_time=body.startTime,
            end_time=body.endTime,
            fee_min_lkr=body.feeMinLkr,
            fee_max_lkr=body.feeMaxLkr,
            booking_url=body.bookingUrl,
            source_id=body.sourceId,
            source_url=body.sourceUrl,
            last_observed_at=body.lastObservedAt,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_schedule(schedule)


@router.patch("/admin/schedules/{schedule_id}", response_model=PublishedScheduleResponse)
async def admin_update_schedule(
    schedule_id: UUID,
    body: UpdateScheduleRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> PublishedScheduleResponse:
    raw = body.model_dump(exclude_unset=True)
    reason = raw.pop("reason", body.reason)
    field_map = {
        "dayOfWeek": "day_of_week",
        "startTime": "start_time",
        "endTime": "end_time",
        "feeMinLkr": "fee_min_lkr",
        "feeMaxLkr": "fee_max_lkr",
        "bookingUrl": "booking_url",
        "lastObservedAt": "last_observed_at",
        "isActive": "is_active",
    }
    updates = {field_map[k]: v for k, v in raw.items() if k in field_map}
    try:
        schedule = await repo.update_published_schedule(
            schedule_id,
            updates=updates,
            actor_user_id=actor.id,
            reason=reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_schedule(schedule)


@router.post(
    "/admin/specialties",
    response_model=SpecialtyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_specialty(
    body: CreateSpecialtyRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> SpecialtyResponse:
    try:
        specialty = await repo.create_specialty(
            code=body.code,
            name_i18n=body.nameI18n,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_specialty(specialty)


@router.post(
    "/admin/specialty-aliases",
    response_model=SpecialtyAliasResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_specialty_alias(
    body: CreateSpecialtyAliasRequest,
    actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
) -> SpecialtyAliasResponse:
    try:
        alias = await repo.create_specialty_alias(
            specialty_code=body.specialtyCode,
            alias=body.alias,
            source_hint=body.sourceHint,
            actor_user_id=actor.id,
            reason=body.reason,
        )
    except CatalogDomainError as exc:
        raise _translate_domain_error(exc) from exc
    return _serialize_alias(alias)


@router.get("/admin/revisions", response_model=list[CatalogRevisionResponse])
async def admin_list_revisions(
    _actor: CatalogAdminUser,
    repo: Annotated[CatalogRepository, Depends(get_catalog_repository)],
    entityType: Annotated[CatalogEntityType | None, Query()] = None,
    entityId: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[CatalogRevisionResponse]:
    revisions = await repo.list_revisions(
        entity_type=entityType,
        entity_id=entityId,
        limit=limit,
    )
    return [_serialize_revision(r) for r in revisions]

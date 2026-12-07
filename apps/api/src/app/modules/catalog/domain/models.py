from dataclasses import dataclass, field
from datetime import datetime, time
from enum import StrEnum
from uuid import UUID


class SlmcRegisterType(StrEnum):
    GENERAL = "general"
    SPECIALIST = "specialist"


class VerificationStatus(StrEnum):
    SPECIALIST_VERIFIED = "specialist_verified"
    GENERAL_VERIFIED = "general_verified"
    UNVERIFIED_SOURCED = "unverified_sourced"
    VERIFICATION_EXPIRED = "verification_expired"


class VerificationMethod(StrEnum):
    MANUAL_SLMC_LOOKUP = "manual_slmc_lookup"
    HOSPITAL_ATTESTATION = "hospital_attestation"
    SLMC_DATA_FEED = "slmc_data_feed"


class PublicationStatus(StrEnum):
    ACTIVE = "active"
    HIDDEN = "hidden"
    SUPPRESSED_OPT_OUT = "suppressed_opt_out"


class ScheduleFreshness(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    HIDDEN_EXPIRED = "hidden_expired"


class CatalogEntityType(StrEnum):
    SPECIALTY = "specialty"
    SPECIALTY_ALIAS = "specialty_alias"
    HOSPITAL = "hospital"
    DOCTOR = "doctor"
    DOCTOR_HOSPITAL = "doctor_hospital"
    PUBLISHED_SCHEDULE = "published_schedule"


class CatalogRevisionAction(StrEnum):
    CREATE = "create"
    UPDATE = "update"
    VERIFY = "verify"
    MERGE = "merge"
    SUPPRESS_OPT_OUT = "suppress_opt_out"
    DEACTIVATE = "deactivate"


@dataclass(frozen=True)
class CanonicalSpecialtySeed:
    code: str
    name_en: str
    name_si: str | None = None
    name_ta: str | None = None


@dataclass(frozen=True)
class SpecialtyAliasSeed:
    alias: str
    specialty_code: str
    source_hint: str | None = None


@dataclass(frozen=True)
class Specialty:
    id: UUID
    code: str
    name_i18n: dict[str, str | None]
    is_active: bool


@dataclass(frozen=True)
class SpecialtyAlias:
    id: UUID
    specialty_id: UUID
    specialty_code: str
    alias: str
    normalized_alias: str
    source_hint: str | None


@dataclass(frozen=True)
class DoctorSpecialtyLink:
    specialty: Specialty
    is_primary: bool


@dataclass(frozen=True)
class Hospital:
    id: UUID
    name_i18n: dict[str, str | None]
    branch_name: str | None
    address: str | None
    city: str | None
    district: str | None
    province: str | None
    latitude: float | None
    longitude: float | None
    phone: str | None
    website_url: str | None
    default_booking_url: str | None
    is_active: bool


@dataclass(frozen=True)
class PublishedSchedule:
    id: UUID
    doctor_hospital_id: UUID
    day_of_week: int
    start_time: time
    end_time: time | None
    fee_min_lkr: int | None
    fee_max_lkr: int | None
    booking_url: str | None
    source_id: UUID | None
    source_url: str | None
    last_observed_at: datetime
    freshness: ScheduleFreshness
    freshness_label: str | None
    is_active: bool


@dataclass(frozen=True)
class DoctorHospitalAffiliation:
    id: UUID
    doctor_id: UUID
    hospital: Hospital
    booking_url: str | None
    consultation_notes: str | None
    source_id: UUID | None
    source_label: str | None
    source_url: str | None
    last_observed_at: datetime
    is_active: bool
    schedules: tuple[PublishedSchedule, ...] = field(default_factory=tuple)
    distance_km: float | None = None
    schedule_notice: str | None = None


@dataclass(frozen=True)
class DoctorProfile:
    id: UUID
    canonical_name: str
    normalized_name: str
    title: str | None
    qualifications_text: str | None
    photo_url: str | None
    slmc_number: str | None
    slmc_register_type: SlmcRegisterType | None
    verification_status: VerificationStatus
    effective_verification_status: VerificationStatus
    verification_badge_label: str
    verified_at: datetime | None
    verified_by_user_id: UUID | None
    verification_method: VerificationMethod | None
    verification_expires_at: datetime | None
    publication_status: PublicationStatus
    merged_into_doctor_id: UUID | None
    specialties: tuple[DoctorSpecialtyLink, ...] = field(default_factory=tuple)
    affiliations: tuple[DoctorHospitalAffiliation, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DoctorSearchFilters:
    specialty_codes: tuple[str, ...] = field(default_factory=tuple)
    query: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    radius_km: float = 15.0
    district: str | None = None
    city: str | None = None
    hospital_id: UUID | None = None
    day_of_week: int | None = None
    verified_only: bool = False
    limit: int = 20
    offset: int = 0


@dataclass(frozen=True)
class DoctorSearchHit:
    doctor: DoctorProfile
    nearest_distance_km: float | None
    matched_primary_specialty: bool
    best_schedule_freshness: ScheduleFreshness | None


@dataclass(frozen=True)
class DoctorSearchResult:
    items: tuple[DoctorSearchHit, ...]
    total: int
    applied_radius_km: float | None
    used_district_fallback: bool


@dataclass(frozen=True)
class CatalogRevision:
    id: UUID
    entity_type: CatalogEntityType
    entity_id: UUID
    action: CatalogRevisionAction
    before_snapshot: dict[str, object] | None
    after_snapshot: dict[str, object] | None
    actor_user_id: UUID | None
    reason: str
    created_at: datetime


@dataclass(frozen=True)
class DoctorDuplicateCandidate:
    doctor_id: UUID
    canonical_name: str
    similarity: float


@dataclass(frozen=True)
class DoctorIngestionMatch:
    matched_doctor: DoctorProfile | None
    match_method: str | None
    candidates: tuple[DoctorDuplicateCandidate, ...] = field(default_factory=tuple)

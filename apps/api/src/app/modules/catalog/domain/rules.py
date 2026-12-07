import hashlib
import re
from datetime import datetime, timedelta

from app.modules.catalog.domain.models import (
    CanonicalSpecialtySeed,
    ScheduleFreshness,
    SpecialtyAliasSeed,
    VerificationStatus,
)

FRESH_SCHEDULE_MAX_AGE = timedelta(days=30)
STALE_SCHEDULE_MAX_AGE = timedelta(days=90)
DEFAULT_VERIFICATION_TTL = timedelta(days=365)

_TITLE_PREFIX_RE = re.compile(
    r"^(?:(?:dr|prof|professor|mr|mrs|ms|miss|vidya\s+jyothi|deshamanya)\.?\s*|\((?:mrs|ms|mr|dr)\.?\)\s*)+",
    flags=re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_WHITESPACE_RE = re.compile(r"\s+")

CANONICAL_SPECIALTIES: tuple[CanonicalSpecialtySeed, ...] = (
    CanonicalSpecialtySeed(code="general_medicine", name_en="General Medicine"),
    CanonicalSpecialtySeed(code="cardiology", name_en="Cardiology"),
    CanonicalSpecialtySeed(code="dermatology", name_en="Dermatology"),
    CanonicalSpecialtySeed(code="ent", name_en="ENT (Ear, Nose & Throat)"),
    CanonicalSpecialtySeed(code="gastroenterology", name_en="Gastroenterology"),
    CanonicalSpecialtySeed(code="general_surgery", name_en="General Surgery"),
    CanonicalSpecialtySeed(code="neurology", name_en="Neurology"),
    CanonicalSpecialtySeed(
        code="obstetrics_gynaecology",
        name_en="Obstetrics & Gynaecology",
    ),
    CanonicalSpecialtySeed(code="ophthalmology", name_en="Ophthalmology"),
    CanonicalSpecialtySeed(code="orthopaedics", name_en="Orthopaedics"),
    CanonicalSpecialtySeed(code="paediatrics", name_en="Paediatrics"),
    CanonicalSpecialtySeed(code="psychiatry", name_en="Psychiatry"),
    CanonicalSpecialtySeed(code="pulmonology", name_en="Pulmonology"),
    CanonicalSpecialtySeed(code="urology", name_en="Urology"),
    CanonicalSpecialtySeed(code="endocrinology", name_en="Endocrinology"),
    CanonicalSpecialtySeed(code="nephrology", name_en="Nephrology"),
    CanonicalSpecialtySeed(code="rheumatology", name_en="Rheumatology"),
    CanonicalSpecialtySeed(code="oncology", name_en="Oncology"),
    CanonicalSpecialtySeed(code="dental_surgery", name_en="Dental Surgery"),
)

STARTER_SPECIALTY_ALIASES: tuple[SpecialtyAliasSeed, ...] = (
    SpecialtyAliasSeed(alias="VP", specialty_code="general_medicine"),
    SpecialtyAliasSeed(alias="Consultant Physician", specialty_code="general_medicine"),
    SpecialtyAliasSeed(alias="General Physician", specialty_code="general_medicine"),
    SpecialtyAliasSeed(alias="Family Physician", specialty_code="general_medicine"),
    SpecialtyAliasSeed(alias="OPD", specialty_code="general_medicine"),
    SpecialtyAliasSeed(alias="VOG", specialty_code="obstetrics_gynaecology"),
    SpecialtyAliasSeed(alias="OBG", specialty_code="obstetrics_gynaecology"),
    SpecialtyAliasSeed(alias="OB/GYN", specialty_code="obstetrics_gynaecology"),
    SpecialtyAliasSeed(alias="Gynaecologist", specialty_code="obstetrics_gynaecology"),
    SpecialtyAliasSeed(alias="ENT Surgeon", specialty_code="ent"),
    SpecialtyAliasSeed(alias="Otolaryngology", specialty_code="ent"),
    SpecialtyAliasSeed(alias="Cardiologist", specialty_code="cardiology"),
    SpecialtyAliasSeed(alias="Heart Specialist", specialty_code="cardiology"),
    SpecialtyAliasSeed(alias="Dermatologist", specialty_code="dermatology"),
    SpecialtyAliasSeed(alias="Skin Specialist", specialty_code="dermatology"),
    SpecialtyAliasSeed(alias="Gastroenterologist", specialty_code="gastroenterology"),
    SpecialtyAliasSeed(alias="General Surgeon", specialty_code="general_surgery"),
    SpecialtyAliasSeed(alias="Neurologist", specialty_code="neurology"),
    SpecialtyAliasSeed(alias="Eye Surgeon", specialty_code="ophthalmology"),
    SpecialtyAliasSeed(alias="Ophthalmologist", specialty_code="ophthalmology"),
    SpecialtyAliasSeed(alias="Orthopaedic Surgeon", specialty_code="orthopaedics"),
    SpecialtyAliasSeed(alias="Orthopedics", specialty_code="orthopaedics"),
    SpecialtyAliasSeed(alias="Paediatrician", specialty_code="paediatrics"),
    SpecialtyAliasSeed(alias="Pediatrics", specialty_code="paediatrics"),
    SpecialtyAliasSeed(alias="Child Specialist", specialty_code="paediatrics"),
    SpecialtyAliasSeed(alias="Psychiatrist", specialty_code="psychiatry"),
    SpecialtyAliasSeed(alias="Chest Physician", specialty_code="pulmonology"),
    SpecialtyAliasSeed(alias="Respiratory Physician", specialty_code="pulmonology"),
    SpecialtyAliasSeed(alias="Urologist", specialty_code="urology"),
    SpecialtyAliasSeed(alias="Endocrinologist", specialty_code="endocrinology"),
    SpecialtyAliasSeed(alias="Diabetologist", specialty_code="endocrinology"),
    SpecialtyAliasSeed(alias="Nephrologist", specialty_code="nephrology"),
    SpecialtyAliasSeed(alias="Kidney Specialist", specialty_code="nephrology"),
    SpecialtyAliasSeed(alias="Rheumatologist", specialty_code="rheumatology"),
    SpecialtyAliasSeed(alias="Oncologist", specialty_code="oncology"),
    SpecialtyAliasSeed(alias="Cancer Specialist", specialty_code="oncology"),
    SpecialtyAliasSeed(alias="Dentist", specialty_code="dental_surgery"),
    SpecialtyAliasSeed(alias="Dental Surgeon", specialty_code="dental_surgery"),
    # Ninewells Hospital static directory headers (Ticket 13)
    SpecialtyAliasSeed(
        alias="Consultant Obstetrician and Gynaecologist",
        specialty_code="obstetrics_gynaecology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Paediatrician",
        specialty_code="paediatrics",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Cardiologist",
        specialty_code="cardiology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Dermatologist",
        specialty_code="dermatology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant General Surgeon",
        specialty_code="general_surgery",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Orthopaedic Surgeon",
        specialty_code="orthopaedics",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant ENT Surgeon",
        specialty_code="ent",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Neurologist",
        specialty_code="neurology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Psychiatrist",
        specialty_code="psychiatry",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Ophthalmologist",
        specialty_code="ophthalmology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Urologist",
        specialty_code="urology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Gastroenterologist",
        specialty_code="gastroenterology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Endocrinologist",
        specialty_code="endocrinology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Pulmonologist",
        specialty_code="pulmonology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Nephrologist",
        specialty_code="nephrology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Oncologist",
        specialty_code="oncology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Rheumatologist",
        specialty_code="rheumatology",
        source_hint="ninewells",
    ),
    SpecialtyAliasSeed(
        alias="Consultant Dental Surgeon",
        specialty_code="dental_surgery",
        source_hint="ninewells",
    ),
)


def normalize_name(value: str) -> str:
    """Normalize a doctor name for deterministic deduplication and trigram search."""
    cleaned = value.strip()
    while True:
        updated = _TITLE_PREFIX_RE.sub("", cleaned).strip()
        if updated == cleaned:
            break
        cleaned = updated
    cleaned = _NON_ALNUM_RE.sub(" ", cleaned.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def normalize_alias(value: str) -> str:
    """Normalize a specialty code or alias for case-insensitive lookup."""
    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def compute_suppression_tombstone_hash(canonical_name: str, slmc_number: str | None = None) -> str:
    """Compute an irreversible SHA-256 hash so PDPA-suppressed doctors are never resurrected.

    Keyed on normalized canonical name so hospital directories that omit SLMC numbers
    (ADR-0004) cannot resurrect an opted-out doctor with slmc_number=None.
    """
    _ = slmc_number
    norm_name = normalize_name(canonical_name)
    payload = f"medibridge:pdpa-opt-out:v1|{norm_name}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def classify_schedule_freshness(last_observed_at: datetime, now: datetime) -> ScheduleFreshness:
    """Classify Published Schedule freshness using ADR-0004 30d/90d thresholds."""
    age = now - last_observed_at
    if age <= FRESH_SCHEDULE_MAX_AGE:
        return ScheduleFreshness.FRESH
    if age <= STALE_SCHEDULE_MAX_AGE:
        return ScheduleFreshness.STALE
    return ScheduleFreshness.HIDDEN_EXPIRED


def freshness_badge_label(freshness: ScheduleFreshness) -> str | None:
    if freshness == ScheduleFreshness.STALE:
        return "May be outdated"
    if freshness == ScheduleFreshness.HIDDEN_EXPIRED:
        return "Check hospital for current schedule"
    return None


def freshness_rank(freshness: ScheduleFreshness | None) -> int:
    if freshness == ScheduleFreshness.FRESH:
        return 0
    if freshness == ScheduleFreshness.STALE:
        return 1
    return 2


def verification_rank(status: VerificationStatus) -> int:
    if status == VerificationStatus.SPECIALIST_VERIFIED:
        return 0
    if status == VerificationStatus.GENERAL_VERIFIED:
        return 1
    if status == VerificationStatus.UNVERIFIED_SOURCED:
        return 2
    return 3


def effective_verification_status(
    status: VerificationStatus,
    verification_expires_at: datetime | None,
    now: datetime,
) -> VerificationStatus:
    if (
        status in (VerificationStatus.SPECIALIST_VERIFIED, VerificationStatus.GENERAL_VERIFIED)
        and verification_expires_at is not None
        and verification_expires_at < now
    ):
        return VerificationStatus.VERIFICATION_EXPIRED
    return status


def verification_badge_label(
    status: VerificationStatus,
    source_hospital_name: str | None,
) -> str:
    if status == VerificationStatus.SPECIALIST_VERIFIED:
        return "Verified Specialist (SLMC)"
    if status == VerificationStatus.GENERAL_VERIFIED:
        return "Verified Doctor (SLMC)"
    if status == VerificationStatus.UNVERIFIED_SOURCED:
        if source_hospital_name:
            return f"Unverified — sourced from {source_hospital_name}"
        return "Unverified — sourced from hospital directory"
    return "Verification expired"

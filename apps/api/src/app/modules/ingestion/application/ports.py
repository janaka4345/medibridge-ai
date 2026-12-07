from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from uuid import UUID


class CrawlDispatcher(Protocol):
    """Port for dispatching queued Crawl Runs to the isolated crawler worker (ADR-0004)."""

    async def dispatch_crawl_run(self, crawl_run_id: UUID) -> str:
        """Enqueue a Crawl Run and return a task identifier."""
        ...


@dataclass(frozen=True, slots=True)
class CatalogDoctorSnapshot:
    id: UUID
    canonical_name: str
    title: str | None
    qualifications_text: str | None
    photo_url: str | None
    slmc_number: str | None
    specialty_codes: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class CatalogDuplicateHit:
    doctor_id: UUID
    canonical_name: str
    similarity: float


@dataclass(frozen=True, slots=True)
class CatalogDoctorMatch:
    matched_doctor: CatalogDoctorSnapshot | None
    match_method: str | None
    candidates: tuple[CatalogDuplicateHit, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class CatalogHospitalSnapshot:
    id: UUID
    name_en: str | None
    branch_name: str | None
    address: str | None
    city: str | None
    district: str | None
    phone: str | None
    website_url: str | None
    default_booking_url: str | None


class CatalogGateway(Protocol):
    """Port over catalog/interface.py decoupling ingestion infrastructure from presentation."""

    async def is_doctor_suppressed_opt_out(
        self, *, canonical_name: str, slmc_number: str | None = None
    ) -> bool: ...

    async def resolve_specialty_codes(self, labels: Sequence[str]) -> dict[str, str]: ...

    async def match_doctor(
        self,
        *,
        source_id: UUID,
        external_source_key: str,
        canonical_name: str,
        slmc_number: str | None = None,
    ) -> CatalogDoctorMatch: ...

    async def find_hospital(
        self, *, hospital_name: str, branch_name: str | None = None
    ) -> CatalogHospitalSnapshot | None: ...

    async def touch_doctor_heartbeat(
        self,
        *,
        doctor_id: UUID,
        source_id: UUID,
        hospital_name: str | None,
        observed_at: datetime,
    ) -> int: ...

    async def create_specialty_alias(
        self,
        *,
        actor_user_id: UUID,
        specialty_code: str,
        alias: str,
        source_hint: str | None,
        reason: str,
    ) -> None: ...

    async def apply_approved_doctor(
        self,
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
    ) -> UUID: ...

    async def apply_merged_doctor(
        self,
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
    ) -> UUID: ...

    async def apply_approved_hospital(
        self,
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
    ) -> UUID: ...

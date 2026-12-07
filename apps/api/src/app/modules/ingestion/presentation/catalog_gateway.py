from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.interface import (
    apply_approved_doctor_staged_change,
    apply_approved_hospital_staged_change,
    apply_merged_doctor_staged_change,
    create_specialty_alias_for_ingestion,
    find_hospital_for_ingestion,
    is_doctor_suppressed_opt_out,
    match_doctor_for_ingestion,
    resolve_specialty_codes,
    touch_doctor_observation_heartbeat,
)
from app.modules.ingestion.application.ports import (
    CatalogDoctorMatch,
    CatalogDoctorSnapshot,
    CatalogDuplicateHit,
    CatalogGateway,
    CatalogHospitalSnapshot,
)


class CatalogInterfaceGateway(CatalogGateway):
    """Presentation-layer adapter over catalog/interface.py for ingestion use cases."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def is_doctor_suppressed_opt_out(
        self, *, canonical_name: str, slmc_number: str | None = None
    ) -> bool:
        return await is_doctor_suppressed_opt_out(
            self._session, canonical_name=canonical_name, slmc_number=slmc_number
        )

    async def resolve_specialty_codes(self, labels: Sequence[str]) -> dict[str, str]:
        resolved = await resolve_specialty_codes(self._session, labels)
        return {label: spec.code for label, spec in resolved.items()}

    async def match_doctor(
        self,
        *,
        source_id: UUID,
        external_source_key: str,
        canonical_name: str,
        slmc_number: str | None = None,
    ) -> CatalogDoctorMatch:
        match = await match_doctor_for_ingestion(
            self._session,
            source_id=source_id,
            external_source_key=external_source_key,
            canonical_name=canonical_name,
            slmc_number=slmc_number,
        )
        matched_snap: CatalogDoctorSnapshot | None = None
        if match.matched_doctor is not None:
            doc = match.matched_doctor
            matched_snap = CatalogDoctorSnapshot(
                id=doc.id,
                canonical_name=doc.canonical_name,
                title=doc.title,
                qualifications_text=doc.qualifications_text,
                photo_url=doc.photo_url,
                slmc_number=doc.slmc_number,
                specialty_codes=tuple(s.specialty.code for s in doc.specialties),
            )
        candidates = tuple(
            CatalogDuplicateHit(
                doctor_id=c.doctor_id,
                canonical_name=c.canonical_name,
                similarity=c.similarity,
            )
            for c in match.candidates
        )
        return CatalogDoctorMatch(
            matched_doctor=matched_snap,
            match_method=match.match_method,
            candidates=candidates,
        )

    async def find_hospital(
        self, *, hospital_name: str, branch_name: str | None = None
    ) -> CatalogHospitalSnapshot | None:
        hosp = await find_hospital_for_ingestion(
            self._session, hospital_name=hospital_name, branch_name=branch_name
        )
        if hosp is None:
            return None
        return CatalogHospitalSnapshot(
            id=hosp.id,
            name_en=hosp.name_i18n.get("en"),
            branch_name=hosp.branch_name,
            address=hosp.address,
            city=hosp.city,
            district=hosp.district,
            phone=hosp.phone,
            website_url=hosp.website_url,
            default_booking_url=hosp.default_booking_url,
        )

    async def touch_doctor_heartbeat(
        self,
        *,
        doctor_id: UUID,
        source_id: UUID,
        hospital_name: str | None,
        observed_at: datetime,
    ) -> int:
        return await touch_doctor_observation_heartbeat(
            self._session,
            doctor_id=doctor_id,
            source_id=source_id,
            hospital_name=hospital_name,
            observed_at=observed_at,
        )

    async def create_specialty_alias(
        self,
        *,
        actor_user_id: UUID,
        specialty_code: str,
        alias: str,
        source_hint: str | None,
        reason: str,
    ) -> None:
        await create_specialty_alias_for_ingestion(
            self._session,
            actor_user_id=actor_user_id,
            specialty_code=specialty_code,
            alias=alias,
            source_hint=source_hint,
            reason=reason,
        )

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
    ) -> UUID:
        doctor = await apply_approved_doctor_staged_change(
            self._session,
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
        return doctor.id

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
    ) -> UUID:
        doctor = await apply_merged_doctor_staged_change(
            self._session,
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
        return doctor.id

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
    ) -> UUID:
        hospital = await apply_approved_hospital_staged_change(
            self._session,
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
        return hospital.id

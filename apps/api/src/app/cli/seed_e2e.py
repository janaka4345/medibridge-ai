"""Fail-closed deterministic fixture seeder for local and test environments only."""

import asyncio
import sys
from datetime import UTC, datetime, time, timedelta
from uuid import NAMESPACE_DNS, UUID, uuid5

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog.domain.models import (
    PublicationStatus,
    SlmcRegisterType,
    VerificationMethod,
    VerificationStatus,
)
from app.modules.catalog.infrastructure.orm import (
    DoctorHospitalORM,
    DoctorORM,
    HospitalORM,
    PublishedScheduleORM,
)
from app.modules.catalog.infrastructure.repository import CatalogRepository
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_engine, get_async_sessionmaker

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

ALLOWED_E2E_SEED_ENVS = frozenset({"local", "test"})


def _fixture_uuid(key: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"medibridge.e2e.{key}")


HOSPITAL_DURDANS_ID = _fixture_uuid("hospital.durdans")
HOSPITAL_ASIRI_CENTRAL_ID = _fixture_uuid("hospital.asiri_central")
HOSPITAL_NINEWELLS_ID = _fixture_uuid("hospital.ninewells")
HOSPITAL_ASIRI_KANDY_ID = _fixture_uuid("hospital.asiri_kandy")

DOCTOR_RUWAN_ID = _fixture_uuid("doctor.ruwan_jayawardena")
DOCTOR_NIMALI_ID = _fixture_uuid("doctor.nimali_perera")
DOCTOR_KASUN_ID = _fixture_uuid("doctor.kasun_bandara")
DOCTOR_DILSHAN_ID = _fixture_uuid("doctor.dilshan_fernando")
DOCTOR_ANOMA_ID = _fixture_uuid("doctor.anoma_wijesinghe")


def assert_e2e_seed_allowed(settings: Settings) -> None:
    """Fail closed if APP_ENV is not 'local' or 'test'."""
    if settings.app_env not in ALLOWED_E2E_SEED_ENVS:
        raise RuntimeError(
            f"Refusing to run seed_e2e when APP_ENV={settings.app_env!r}. "
            "seed_e2e is strictly restricted to APP_ENV in {'local', 'test'}."
        )


async def _ensure_hospital(
    session: AsyncSession,
    repo: CatalogRepository,
    *,
    hospital_id: UUID,
    name_en: str,
    branch_name: str,
    address: str,
    city: str,
    district: str,
    province: str,
    latitude: float,
    longitude: float,
    phone: str,
    website_url: str,
    default_booking_url: str,
) -> None:
    existing = await session.get(HospitalORM, hospital_id)
    if existing is not None:
        return
    await repo.create_hospital(
        hospital_id=hospital_id,
        name_i18n={"en": name_en, "si": None, "ta": None},
        branch_name=branch_name,
        address=address,
        city=city,
        district=district,
        province=province,
        latitude=latitude,
        longitude=longitude,
        phone=phone,
        website_url=website_url,
        default_booking_url=default_booking_url,
        actor_user_id=None,
        reason="Deterministic E2E fixture seed",
    )


async def _ensure_doctor_fixture(
    session: AsyncSession,
    repo: CatalogRepository,
    *,
    doctor_id: UUID,
    canonical_name: str,
    title: str,
    qualifications_text: str,
    slmc_number: str | None,
    slmc_register_type: SlmcRegisterType | None,
    verification_status: VerificationStatus,
    specialties: list[tuple[str, bool]],
    hospital_id: UUID,
    source_label: str,
    source_url: str,
    schedule_day: int,
    schedule_start: time,
    schedule_end: time,
    fee_min_lkr: int,
    fee_max_lkr: int,
    schedule_observed_at: datetime,
) -> None:
    existing = await session.get(DoctorORM, doctor_id)
    if existing is None:
        await repo.create_doctor(
            doctor_id=doctor_id,
            canonical_name=canonical_name,
            title=title,
            qualifications_text=qualifications_text,
            photo_url=None,
            slmc_number=slmc_number,
            slmc_register_type=slmc_register_type,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=specialties,
            actor_user_id=None,
            reason="Deterministic E2E fixture seed",
        )
        if (
            verification_status
            in (VerificationStatus.SPECIALIST_VERIFIED, VerificationStatus.GENERAL_VERIFIED)
            and slmc_number is not None
            and slmc_register_type is not None
        ):
            await repo.verify_doctor(
                doctor_id,
                slmc_number=slmc_number,
                slmc_register_type=slmc_register_type,
                verification_method=VerificationMethod.MANUAL_SLMC_LOOKUP,
                actor_user_id=None,
                reason="Deterministic E2E fixture verification",
            )

    existing_aff = await session.scalar(
        select(DoctorHospitalORM).where(
            DoctorHospitalORM.doctor_id == doctor_id,
            DoctorHospitalORM.hospital_id == hospital_id,
        )
    )
    if existing_aff is None:
        aff = await repo.upsert_doctor_hospital(
            doctor_id=doctor_id,
            hospital_id=hospital_id,
            booking_url=source_url,
            consultation_notes="Channeling by appointment",
            source_id=None,
            source_label=source_label,
            source_url=source_url,
            last_observed_at=schedule_observed_at,
            is_active=True,
            actor_user_id=None,
            reason="Deterministic E2E fixture affiliation",
        )
        aff_id = aff.id
    else:
        aff_id = existing_aff.id

    existing_sched = await session.scalar(
        select(PublishedScheduleORM).where(
            PublishedScheduleORM.doctor_hospital_id == aff_id,
            PublishedScheduleORM.day_of_week == schedule_day,
            PublishedScheduleORM.start_time == schedule_start,
        )
    )
    if existing_sched is None:
        await repo.create_published_schedule(
            doctor_hospital_id=aff_id,
            day_of_week=schedule_day,
            start_time=schedule_start,
            end_time=schedule_end,
            fee_min_lkr=fee_min_lkr,
            fee_max_lkr=fee_max_lkr,
            booking_url=source_url,
            source_id=None,
            source_url=source_url,
            last_observed_at=schedule_observed_at,
            actor_user_id=None,
            reason="Deterministic E2E fixture schedule",
        )


async def seed_e2e_fixtures(
    session: AsyncSession,
    *,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    """Fail-closed idempotent E2E fixture seeder."""
    effective_settings = settings or get_settings()
    assert_e2e_seed_allowed(effective_settings)

    ref_now = now or datetime.now(UTC)
    repo = CatalogRepository(session)
    specs_created, aliases_created = await repo.seed_canonical_specialties_and_aliases()

    await _ensure_hospital(
        session,
        repo,
        hospital_id=HOSPITAL_DURDANS_ID,
        name_en="Durdans Hospital",
        branch_name="Colombo 03",
        address="3 Alfred Place, Colombo 00300",
        city="Colombo",
        district="Colombo",
        province="Western",
        latitude=6.9022,
        longitude=79.8529,
        phone="+94 11 214 0000",
        website_url="https://www.durdans.com",
        default_booking_url="https://www.durdans.com/channeling",
    )
    await _ensure_hospital(
        session,
        repo,
        hospital_id=HOSPITAL_ASIRI_CENTRAL_ID,
        name_en="Asiri Central Hospital",
        branch_name="Colombo 10",
        address="114 Norris Canal Road, Colombo 01000",
        city="Colombo",
        district="Colombo",
        province="Western",
        latitude=6.9219,
        longitude=79.8659,
        phone="+94 11 466 5500",
        website_url="https://www.asirihealth.com",
        default_booking_url="https://www.asirihealth.com/channeling",
    )
    await _ensure_hospital(
        session,
        repo,
        hospital_id=HOSPITAL_NINEWELLS_ID,
        name_en="Ninewells Hospital",
        branch_name="Colombo 05",
        address="55/1 Kirimandala Mawatha, Colombo 00500",
        city="Colombo",
        district="Colombo",
        province="Western",
        latitude=6.8891,
        longitude=79.8768,
        phone="+94 11 204 9999",
        website_url="https://www.ninewellshospital.lk",
        default_booking_url="https://www.ninewellshospital.lk/channeling",
    )
    await _ensure_hospital(
        session,
        repo,
        hospital_id=HOSPITAL_ASIRI_KANDY_ID,
        name_en="Asiri Hospital Kandy",
        branch_name="Kandy",
        address="907 Peradeniya Road, Kandy 20000",
        city="Kandy",
        district="Kandy",
        province="Central",
        latitude=7.2906,
        longitude=80.6337,
        phone="+94 81 452 8800",
        website_url="https://www.asirihealth.com",
        default_booking_url="https://www.asirihealth.com/kandy",
    )

    await _ensure_doctor_fixture(
        session,
        repo,
        doctor_id=DOCTOR_RUWAN_ID,
        canonical_name="Dr. Ruwan Jayawardena",
        title="Consultant Cardiologist",
        qualifications_text="MBBS (Colombo), MD (Medicine), MRCP (UK)",
        slmc_number="SLMC-SPEC-1001",
        slmc_register_type=SlmcRegisterType.SPECIALIST,
        verification_status=VerificationStatus.SPECIALIST_VERIFIED,
        specialties=[("cardiology", True), ("general_medicine", False)],
        hospital_id=HOSPITAL_DURDANS_ID,
        source_label="Durdans Hospital",
        source_url="https://www.durdans.com/doctors/ruwan-jayawardena",
        schedule_day=1,
        schedule_start=time(16, 0),
        schedule_end=time(18, 30),
        fee_min_lkr=3500,
        fee_max_lkr=4500,
        schedule_observed_at=ref_now - timedelta(days=2),
    )
    await _ensure_doctor_fixture(
        session,
        repo,
        doctor_id=DOCTOR_NIMALI_ID,
        canonical_name="Dr. Nimali Perera",
        title="Consultant Physician",
        qualifications_text="MBBS (Peradeniya), MD (Medicine)",
        slmc_number="SLMC-GEN-2001",
        slmc_register_type=SlmcRegisterType.GENERAL,
        verification_status=VerificationStatus.GENERAL_VERIFIED,
        specialties=[("general_medicine", True), ("cardiology", False)],
        hospital_id=HOSPITAL_ASIRI_CENTRAL_ID,
        source_label="Asiri Central Hospital",
        source_url="https://www.asirihealth.com/doctors/nimali-perera",
        schedule_day=2,
        schedule_start=time(17, 0),
        schedule_end=time(19, 0),
        fee_min_lkr=2500,
        fee_max_lkr=3200,
        schedule_observed_at=ref_now - timedelta(days=5),
    )
    await _ensure_doctor_fixture(
        session,
        repo,
        doctor_id=DOCTOR_KASUN_ID,
        canonical_name="Dr. Kasun Bandara",
        title="Visiting Cardiologist",
        qualifications_text="MBBS, MD",
        slmc_number=None,
        slmc_register_type=None,
        verification_status=VerificationStatus.UNVERIFIED_SOURCED,
        specialties=[("cardiology", True)],
        hospital_id=HOSPITAL_NINEWELLS_ID,
        source_label="Ninewells Hospital",
        source_url="https://www.ninewellshospital.lk/doctors/kasun-bandara",
        schedule_day=3,
        schedule_start=time(18, 0),
        schedule_end=time(20, 0),
        fee_min_lkr=3000,
        fee_max_lkr=3800,
        schedule_observed_at=ref_now - timedelta(days=45),
    )
    await _ensure_doctor_fixture(
        session,
        repo,
        doctor_id=DOCTOR_DILSHAN_ID,
        canonical_name="Dr. Dilshan Fernando",
        title="Consultant Obstetrician & Gynaecologist",
        qualifications_text="MBBS (Colombo), MS (Obs & Gyn), MRCOG",
        slmc_number="SLMC-SPEC-1002",
        slmc_register_type=SlmcRegisterType.SPECIALIST,
        verification_status=VerificationStatus.SPECIALIST_VERIFIED,
        specialties=[("obstetrics_gynaecology", True)],
        hospital_id=HOSPITAL_NINEWELLS_ID,
        source_label="Ninewells Hospital",
        source_url="https://www.ninewellshospital.lk/doctors/dilshan-fernando",
        schedule_day=4,
        schedule_start=time(15, 30),
        schedule_end=time(17, 30),
        fee_min_lkr=4000,
        fee_max_lkr=5000,
        schedule_observed_at=ref_now - timedelta(days=120),
    )
    await _ensure_doctor_fixture(
        session,
        repo,
        doctor_id=DOCTOR_ANOMA_ID,
        canonical_name="Dr. Anoma Wijesinghe",
        title="Consultant Paediatrician",
        qualifications_text="MBBS (Peradeniya), MD (Paediatrics), DCH",
        slmc_number="SLMC-SPEC-1003",
        slmc_register_type=SlmcRegisterType.SPECIALIST,
        verification_status=VerificationStatus.SPECIALIST_VERIFIED,
        specialties=[("paediatrics", True)],
        hospital_id=HOSPITAL_ASIRI_KANDY_ID,
        source_label="Asiri Hospital Kandy",
        source_url="https://www.asirihealth.com/doctors/anoma-wijesinghe",
        schedule_day=0,
        schedule_start=time(16, 30),
        schedule_end=time(18, 30),
        fee_min_lkr=2800,
        fee_max_lkr=3500,
        schedule_observed_at=ref_now - timedelta(days=3),
    )

    return {
        "specialties_created": specs_created,
        "aliases_created": aliases_created,
        "hospitals": 4,
        "doctors": 5,
    }


async def _main_async() -> None:
    settings = get_settings()
    assert_e2e_seed_allowed(settings)
    session_factory = get_async_sessionmaker()
    try:
        async with session_factory() as session:
            summary = await seed_e2e_fixtures(session, settings=settings)
            print(f"Seeded E2E catalog fixtures: {summary}")
    finally:
        if get_async_engine.cache_info().currsize > 0:
            await get_async_engine().dispose()


def main() -> None:
    asyncio.run(_main_async())


if __name__ == "__main__":
    main()

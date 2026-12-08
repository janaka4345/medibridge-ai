"""Idempotent full Sri Lankan catalog seeder for local testing and dev RDS."""

from dataclasses import dataclass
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
from app.modules.catalog.domain.rules import CANONICAL_SPECIALTIES
from app.modules.catalog.infrastructure.orm import (
    DoctorHospitalORM,
    DoctorORM,
    HospitalORM,
    PublishedScheduleORM,
)
from app.modules.catalog.infrastructure.repository import CatalogRepository


def _full_seed_uuid(key: str) -> UUID:
    return uuid5(NAMESPACE_DNS, f"medibridge.full_seed.{key}")


@dataclass(frozen=True, slots=True)
class HospitalSeedSpec:
    key: str
    name_en: str
    branch_name: str
    address: str
    city: str
    district: str
    province: str
    latitude: float
    longitude: float
    phone: str
    website_url: str
    default_booking_url: str
    source_label: str


@dataclass(frozen=True, slots=True)
class ScheduleSeedSpec:
    hospital_key: str
    day_of_week: int
    start_time: time
    end_time: time
    fee_min_lkr: int
    fee_max_lkr: int
    age_days: int = 2


@dataclass(frozen=True, slots=True)
class DoctorSeedSpec:
    key: str
    canonical_name: str
    title: str
    qualifications_text: str
    primary_specialty: str
    secondary_specialties: tuple[str, ...]
    verification_status: VerificationStatus
    slmc_number: str | None
    schedules: tuple[ScheduleSeedSpec, ...]


FULL_SEED_HOSPITALS: tuple[HospitalSeedSpec, ...] = (
    HospitalSeedSpec(
        key="durdans_colombo",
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
        source_label="Durdans Hospital",
    ),
    HospitalSeedSpec(
        key="asiri_central",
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
        source_label="Asiri Central Hospital",
    ),
    HospitalSeedSpec(
        key="ninewells_colombo",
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
        source_label="Ninewells Hospital",
    ),
    HospitalSeedSpec(
        key="lanka_hospitals",
        name_en="Lanka Hospitals",
        branch_name="Colombo 05",
        address="578 Elvitigala Mawatha, Colombo 00500",
        city="Colombo",
        district="Colombo",
        province="Western",
        latitude=6.8902,
        longitude=79.8769,
        phone="+94 11 543 0000",
        website_url="https://www.lankahospitals.com",
        default_booking_url="https://www.lankahospitals.com/channeling",
        source_label="Lanka Hospitals",
    ),
    HospitalSeedSpec(
        key="nawaloka_colombo",
        name_en="Nawaloka Hospital",
        branch_name="Colombo 02",
        address="23 Deshamanya H K Dharmadasa Mawatha, Colombo 00200",
        city="Colombo",
        district="Colombo",
        province="Western",
        latitude=6.9234,
        longitude=79.8542,
        phone="+94 11 557 7111",
        website_url="https://www.nawaloka.com",
        default_booking_url="https://www.nawaloka.com/channeling",
        source_label="Nawaloka Hospital",
    ),
    HospitalSeedSpec(
        key="asiri_kandy",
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
        source_label="Asiri Hospital Kandy",
    ),
    HospitalSeedSpec(
        key="asiri_galle",
        name_en="Asiri Hospital Galle",
        branch_name="Galle",
        address="10 Wakwella Road, Galle 80000",
        city="Galle",
        district="Galle",
        province="Southern",
        latitude=6.0367,
        longitude=80.2170,
        phone="+94 91 464 0640",
        website_url="https://www.asirihealth.com",
        default_booking_url="https://www.asirihealth.com/galle",
        source_label="Asiri Hospital Galle",
    ),
    HospitalSeedSpec(
        key="nawaloka_negombo",
        name_en="Nawaloka Medicare Negombo",
        branch_name="Negombo",
        address="169 Colombo Road, Negombo 11500",
        city="Negombo",
        district="Gampaha",
        province="Western",
        latitude=7.2083,
        longitude=79.8358,
        phone="+94 31 577 7777",
        website_url="https://www.nawaloka.com",
        default_booking_url="https://www.nawaloka.com/negombo",
        source_label="Nawaloka Medicare Negombo",
    ),
)

_HOSPITALS_BY_KEY: dict[str, HospitalSeedSpec] = {h.key: h for h in FULL_SEED_HOSPITALS}
_HOSPITAL_KEYS: tuple[str, ...] = tuple(h.key for h in FULL_SEED_HOSPITALS)

# 5 realistic doctors per canonical specialty (19 * 5 = 95 doctors).
# Tuple format per specialty:
# (canonical_name, title, qualifications_text, secondary_specialties)
_SPECIALTY_DOCTOR_TEMPLATES: dict[str, tuple[tuple[str, str, str, tuple[str, ...]], ...]] = {
    "general_medicine": (
        (
            "Dr. Senaka Wickramasinghe",
            "Consultant Physician",
            "MBBS (Colombo), MD (Medicine), FRCP (London)",
            (),
        ),
        (
            "Dr. Malkanthi Gunasekara",
            "Consultant Physician",
            "MBBS (Peradeniya), MD (Medicine), MRCP (UK)",
            ("endocrinology",),
        ),
        ("Dr. Tharindu Samarasinghe", "Senior Physician", "MBBS (Colombo), MD (Medicine)", ()),
        (
            "Dr. Nirosha Abeyratne",
            "Consultant Family Physician",
            "MBBS (Sri Jayewardenepura), MD (Family Medicine)",
            (),
        ),
        ("Dr. Ashan Ratnayake", "Visiting Physician", "MBBS (Kelaniya), MD (Medicine)", ()),
    ),
    "cardiology": (
        (
            "Dr. Mahen Wijeratne",
            "Consultant Cardiologist",
            "MBBS (Colombo), MD (Medicine), MRCP (UK)",
            ("general_medicine",),
        ),
        (
            "Dr.Chamari Senanayake",
            "Consultant Interventional Cardiologist",
            "MBBS (Peradeniya), MD, FRCP",
            (),
        ),
        (
            "Dr. Pradeep Karunaratne",
            "Consultant Cardiologist",
            "MBBS (Colombo), MD (Cardiology)",
            (),
        ),
        (
            "Dr. Dulani Ekanayake",
            "Consultant Electrophysiologist",
            "MBBS (Kelaniya), MD, MRCP (UK)",
            (),
        ),
        ("Dr. Sanjaya Herath", "Visiting Cardiologist", "MBBS (Ruhuna), MD (Medicine)", ()),
    ),
    "dermatology": (
        (
            "Dr. Indika Ranasinghe",
            "Consultant Dermatologist",
            "MBBS (Colombo), MD (Dermatology)",
            (),
        ),
        (
            "Dr. Shalini De Silva",
            "Consultant Dermatologist",
            "MBBS (Peradeniya), MD (Dermatology), MRCP",
            (),
        ),
        (
            "Dr. Roshantha Peiris",
            "Consultant Dermatologist",
            "MBBS (Sri Jayewardenepura), MD (Dermatology)",
            (),
        ),
        (
            "Dr. Nadeesha Rajapaksa",
            "Consultant Cosmetic Dermatologist",
            "MBBS (Colombo), MD (Dermatology)",
            (),
        ),
        (
            "Dr. Kavinda Jayasuriya",
            "Visiting Dermatologist",
            "MBBS (Kelaniya), MD (Dermatology)",
            (),
        ),
    ),
    "ent": (
        (
            "Dr. Upul Dissanayake",
            "Consultant ENT Surgeon",
            "MBBS (Colombo), MS (ENT), FRCS (Edinburgh)",
            (),
        ),
        (
            "Dr. Harshani Rodrigo",
            "Consultant ENT & Head Neck Surgeon",
            "MBBS (Peradeniya), MS (Otolaryngology)",
            (),
        ),
        ("Dr. Chathura Amarasinghe", "Consultant ENT Surgeon", "MBBS (Ruhuna), MS (ENT)", ()),
        (
            "Dr. Dinusha Mendis",
            "Consultant ENT Surgeon",
            "MBBS (Colombo), MS (ENT), DOHNS (UK)",
            (),
        ),
        ("Dr. Nuwan Wickramage", "Visiting ENT Surgeon", "MBBS (Kelaniya), MS (ENT)", ()),
    ),
    "gastroenterology": (
        (
            "Dr. Arjuna De Silva",
            "Consultant Gastroenterologist",
            "MBBS (Colombo), MD (Medicine), MRCP (UK)",
            ("general_medicine",),
        ),
        (
            "Dr. Menaka Fernando",
            "Consultant Hepatologist & Gastroenterologist",
            "MBBS (Peradeniya), MD, MRCP",
            (),
        ),
        (
            "Dr. Lakmal Pathirana",
            "Consultant Gastroenterologist",
            "MBBS (Colombo), MD (Gastroenterology)",
            (),
        ),
        (
            "Dr. Gayani Perera",
            "Consultant Gastroenterologist",
            "MBBS (Sri Jayewardenepura), MD (Medicine)",
            (),
        ),
        ("Dr. Suren Alwis", "Visiting Gastroenterologist", "MBBS (Kelaniya), MD (Medicine)", ()),
    ),
    "general_surgery": (
        (
            "Dr. Rohantha Wijesuriya",
            "Consultant General Surgeon",
            "MBBS (Colombo), MS (Surgery), FRCS (Eng)",
            (),
        ),
        (
            "Dr. Kanchana Seneviratne",
            "Consultant Laparoscopic Surgeon",
            "MBBS (Peradeniya), MS (Surgery)",
            (),
        ),
        (
            "Dr. Duminda Jayasinghe",
            "Consultant General & GI Surgeon",
            "MBBS (Colombo), MS (Surgery), MRCS",
            (),
        ),
        (
            "Dr. Thilini Gunawardena",
            "Consultant General Surgeon",
            "MBBS (Ruhuna), MS (Surgery)",
            (),
        ),
        ("Dr. Pubudu Bandara", "Visiting General Surgeon", "MBBS (Kelaniya), MS (Surgery)", ()),
    ),
    "neurology": (
        (
            "Dr. Padma Gunaratne",
            "Consultant Neurologist",
            "MBBS (Colombo), MD (Medicine), FRCP",
            (),
        ),
        (
            "Dr. Darshana Wijegunawardena",
            "Consultant Neurologist",
            "MBBS (Peradeniya), MD (Neurology)",
            (),
        ),
        (
            "Dr. Amila Nanayakkara",
            "Consultant Stroke & Neurologist",
            "MBBS (Colombo), MD, MRCP (Neurology)",
            (),
        ),
        (
            "Dr. Sachini Liyanage",
            "Consultant Neurologist",
            "MBBS (Sri Jayewardenepura), MD (Medicine)",
            (),
        ),
        ("Dr. Janith Kularatne", "Visiting Neurologist", "MBBS (Ruhuna), MD (Medicine)", ()),
    ),
    "obstetrics_gynaecology": (
        (
            "Dr. Vijith Vidyabhushana",
            "Consultant Obstetrician & Gynaecologist",
            "MBBS (Colombo), MS (Obs & Gyn), FRCOG",
            (),
        ),
        (
            "Dr. Rasika Kodituwakku",
            "Consultant Obstetrician & Gynaecologist",
            "MBBS (Peradeniya), MS (Obs & Gyn), MRCOG",
            (),
        ),
        (
            "Dr. Hiruni Jayawardena",
            "Consultant Gynaecologist",
            "MBBS (Colombo), MD (Obs & Gyn)",
            (),
        ),
        (
            "Dr. Chaminda Weerasinghe",
            "Consultant Maternal Fetal Specialist",
            "MBBS (Ruhuna), MS (Obs & Gyn)",
            (),
        ),
        (
            "Dr. Deepika Ranatunga",
            "Visiting Obstetrician & Gynaecologist",
            "MBBS (Kelaniya), MS (Obs & Gyn)",
            (),
        ),
    ),
    "ophthalmology": (
        (
            "Dr. Charith Fonseka",
            "Consultant Eye Surgeon",
            "MBBS (Colombo), MS (Ophthalmology), FRCS",
            (),
        ),
        (
            "Dr. Kusumitha Perera",
            "Consultant Vitreoretinal Surgeon",
            "MBBS (Peradeniya), MD (Ophthalmology)",
            (),
        ),
        (
            "Dr. Malith Somaratne",
            "Consultant Ophthalmologist",
            "MBBS (Colombo), MD (Ophthalmology), MRCOphth",
            (),
        ),
        (
            "Dr. Nayomi Jayaweera",
            "Consultant Paediatric Ophthalmologist",
            "MBBS (Sri Jayewardenepura), MD (Ophthalmology)",
            (),
        ),
        ("Dr. Eranda Senaratne", "Visiting Eye Surgeon", "MBBS (Ruhuna), MD (Ophthalmology)", ()),
    ),
    "orthopaedics": (
        (
            "Dr. Narendra Pinto",
            "Consultant Orthopaedic Surgeon",
            "MBBS (Colombo), MS (Ortho), FRCS",
            (),
        ),
        (
            "Dr. Gihan Rajapakse",
            "Consultant Spine & Orthopaedic Surgeon",
            "MBBS (Peradeniya), MS (Ortho)",
            (),
        ),
        (
            "Dr. Kasuntha Silva",
            "Consultant Sports Orthopaedic Surgeon",
            "MBBS (Colombo), MS (Ortho), MRCS",
            (),
        ),
        (
            "Dr. Vindya Kaluarachchi",
            "Consultant Trauma & Orthopaedic Surgeon",
            "MBBS (Kelaniya), MS (Ortho)",
            (),
        ),
        ("Dr. Ranga Jayakody", "Visiting Orthopaedic Surgeon", "MBBS (Ruhuna), MS (Ortho)", ()),
    ),
    "paediatrics": (
        (
            "Dr. Samanmali Sumanasena",
            "Consultant Paediatrician",
            "MBBS (Colombo), MD (Paediatrics), FRCPCH",
            (),
        ),
        (
            "Dr. Ruwani Gamage",
            "Consultant Neonatologist & Paediatrician",
            "MBBS (Peradeniya), MD (Paediatrics)",
            (),
        ),
        (
            "Dr. Lahiru Wickramarachchi",
            "Consultant Paediatrician",
            "MBBS (Colombo), MD (Paediatrics), DCH",
            (),
        ),
        (
            "Dr. Sanduni Hewage",
            "Consultant Paediatrician",
            "MBBS (Sri Jayewardenepura), MD (Paediatrics)",
            (),
        ),
        ("Dr. Ishara Madushanka", "Visiting Paediatrician", "MBBS (Ruhuna), MD (Paediatrics)", ()),
    ),
    "psychiatry": (
        (
            "Dr. Neil Fernando",
            "Consultant Psychiatrist",
            "MBBS (Colombo), MD (Psychiatry), FRCPsych",
            (),
        ),
        (
            "Dr. Shehan Williams",
            "Consultant Psychiatrist",
            "MBBS (Kelaniya), MD (Psychiatry), MRCPsych",
            (),
        ),
        (
            "Dr. Pavithra Weerasekara",
            "Consultant Child & Adolescent Psychiatrist",
            "MBBS (Peradeniya), MD (Psychiatry)",
            (),
        ),
        (
            "Dr. Anuradha Jayathilaka",
            "Consultant Psychiatrist",
            "MBBS (Colombo), MD (Psychiatry)",
            (),
        ),
        ("Dr. Madhawa Premaratne", "Visiting Psychiatrist", "MBBS (Ruhuna), MD (Psychiatry)", ()),
    ),
    "pulmonology": (
        (
            "Dr. Duminda Yasaratne",
            "Consultant Respiratory Physician",
            "MBBS (Peradeniya), MD (Medicine), FCCP",
            ("general_medicine",),
        ),
        (
            "Dr. Amitha Fernando",
            "Consultant Chest Physician",
            "MBBS (Colombo), MD (Medicine), MRCP (UK)",
            (),
        ),
        (
            "Dr. Supun Chandrasiri",
            "Consultant Pulmonologist",
            "MBBS (Colombo), MD (Respiratory Medicine)",
            (),
        ),
        (
            "Dr. Dilrukshi Alahakoon",
            "Consultant Respiratory Physician",
            "MBBS (Kelaniya), MD (Medicine)",
            (),
        ),
        ("Dr. Chamara Gunathilaka", "Visiting Chest Physician", "MBBS (Ruhuna), MD (Medicine)", ()),
    ),
    "urology": (
        (
            "Dr. Neville Perera",
            "Consultant Urological Surgeon",
            "MBBS (Colombo), MS (Surgery), FRCS (Urol)",
            (),
        ),
        ("Dr. Anura Wijewardena", "Consultant Urologist", "MBBS (Peradeniya), MS (Urology)", ()),
        (
            "Dr. Kalana Wijesinghe",
            "Consultant Endourologist",
            "MBBS (Colombo), MS (Surgery), MRCS",
            (),
        ),
        (
            "Dr. Buddhika Pathiraja",
            "Consultant Urological Surgeon",
            "MBBS (Sri Jayewardenepura), MS (Surgery)",
            (),
        ),
        ("Dr. Tharaka Samarakoon", "Visiting Urologist", "MBBS (Ruhuna), MS (Surgery)", ()),
    ),
    "endocrinology": (
        (
            "Dr. Prasad Katulanda",
            "Consultant Endocrinologist",
            "MBBS (Colombo), MD (Medicine), DPhil (Oxon)",
            ("general_medicine",),
        ),
        (
            "Dr. Uditha Bulugahapitiya",
            "Consultant Endocrinologist & Diabetologist",
            "MBBS (Peradeniya), MD, MRCP (UK)",
            (),
        ),
        (
            "Dr. Manilka Sumanatilleke",
            "Consultant Endocrinologist",
            "MBBS (Colombo), MD (Endocrinology)",
            (),
        ),
        (
            "Dr. Nipunika Vidanagamage",
            "Consultant Diabetologist",
            "MBBS (Kelaniya), MD (Medicine)",
            (),
        ),
        ("Dr. Hasitha Wijeratne", "Visiting Endocrinologist", "MBBS (Ruhuna), MD (Medicine)", ()),
    ),
    "nephrology": (
        (
            "Dr. Rezvi Sheriff",
            "Consultant Nephrologist",
            "MBBS (Colombo), MD (Medicine), FRCP",
            ("general_medicine",),
        ),
        (
            "Dr. Eranga Wijewickrama",
            "Consultant Nephrologist",
            "MBBS (Colombo), MD, MRCP (Nephrology)",
            (),
        ),
        ("Dr. Chula Herath", "Consultant Renal Physician", "MBBS (Peradeniya), MD (Medicine)", ()),
        (
            "Dr. Nilmini Jayasekara",
            "Consultant Nephrologist",
            "MBBS (Sri Jayewardenepura), MD (Medicine)",
            (),
        ),
        ("Dr. Ruwantha Siriwardena", "Visiting Nephrologist", "MBBS (Kelaniya), MD (Medicine)", ()),
    ),
    "rheumatology": (
        (
            "Dr. Lalith Wijayaratne",
            "Consultant Rheumatologist",
            "MBBS (Colombo), MD (Medicine), FRCP",
            (),
        ),
        (
            "Dr. Himantha Atukorale",
            "Consultant Rheumatologist",
            "MBBS (Peradeniya), MD (Rheumatology)",
            (),
        ),
        (
            "Dr. Surangi Jayawardana",
            "Consultant Clinical Rheumatologist",
            "MBBS (Colombo), MD (Medicine), MRCP",
            (),
        ),
        (
            "Dr. Kushantha Gunasekara",
            "Consultant Rheumatologist",
            "MBBS (Kelaniya), MD (Rheumatology)",
            (),
        ),
        ("Dr. Nadeera Perera", "Visiting Rheumatologist", "MBBS (Ruhuna), MD (Medicine)", ()),
    ),
    "oncology": (
        (
            "Dr. Jayantha Balawardena",
            "Consultant Clinical Oncologist",
            "MBBS (Colombo), MD (Radiotherapy & Oncology)",
            (),
        ),
        (
            "Dr. Sanjeeva Gunasekera",
            "Consultant Medical Oncologist",
            "MBBS (Peradeniya), MD (Oncology), MRCP",
            (),
        ),
        ("Dr. Dehan Perera", "Consultant Oncologist", "MBBS (Colombo), MD (Clinical Oncology)", ()),
        (
            "Dr. Yasantha Ariyaratne",
            "Consultant Radiation Oncologist",
            "MBBS (Sri Jayewardenepura), MD (Oncology)",
            (),
        ),
        ("Dr. Thushari Hapuarachchi", "Visiting Oncologist", "MBBS (Kelaniya), MD (Oncology)", ()),
    ),
    "dental_surgery": (
        (
            "Dr. Ajith Ranasinghe",
            "Consultant Oral & Maxillofacial Surgeon",
            "BDS (Peradeniya), MS (OMFS), FDSRCS",
            (),
        ),
        (
            "Dr. Dilani Jayawardena",
            "Consultant Restorative Dental Surgeon",
            "BDS (Peradeniya), MD (Restorative Dentistry)",
            (),
        ),
        ("Dr. Sumudu Perera", "Consultant Orthodontist", "BDS (Peradeniya), MS (Orthodontics)", ()),
        ("Dr. Nalin Wijesekara", "Consultant Dental Surgeon", "BDS (Peradeniya), FDSRCS (Eng)", ()),
        (
            "Dr. Hansini De Alwis",
            "Visiting Dental Surgeon",
            "BDS (Peradeniya), MSc (Dental Surgery)",
            (),
        ),
    ),
}


def _build_full_seed_doctors() -> tuple[DoctorSeedSpec, ...]:
    doctors: list[DoctorSeedSpec] = []
    spec_counter = 1
    gen_counter = 1

    for spec_idx, specialty in enumerate(CANONICAL_SPECIALTIES):
        templates = _SPECIALTY_DOCTOR_TEMPLATES[specialty.code]
        for slot_idx, (raw_name, title, quals, secondary) in enumerate(templates):
            # Normalize accidental missing space after Dr.
            canonical_name = raw_name.replace("Dr.Chamari", "Dr. Chamari")
            key = f"{specialty.code}.{slot_idx + 1}"

            if slot_idx < 3:
                v_status = VerificationStatus.SPECIALIST_VERIFIED
                slmc_number = f"SLMC-FULL-S-{spec_counter:04d}"
                spec_counter += 1
            elif slot_idx == 3:
                v_status = VerificationStatus.GENERAL_VERIFIED
                slmc_number = f"SLMC-FULL-G-{gen_counter:04d}"
                gen_counter += 1
            else:
                v_status = VerificationStatus.UNVERIFIED_SOURCED
                slmc_number = None

            primary_hosp_idx = (spec_idx * 3 + slot_idx) % len(_HOSPITAL_KEYS)
            primary_hosp = _HOSPITAL_KEYS[primary_hosp_idx]
            day_1 = (spec_idx + slot_idx) % 7
            start_hour = 15 + (slot_idx % 4)
            fee_base = 2500 + ((spec_idx % 5) * 400) + (slot_idx * 250)
            age_days = 2 if slot_idx < 4 else 35

            schedules: list[ScheduleSeedSpec] = [
                ScheduleSeedSpec(
                    hospital_key=primary_hosp,
                    day_of_week=day_1,
                    start_time=time(start_hour, 0),
                    end_time=time(start_hour + 2, 0),
                    fee_min_lkr=fee_base,
                    fee_max_lkr=fee_base + 800,
                    age_days=age_days,
                )
            ]

            # Give the first 2 doctors per specialty a second hospital affiliation
            if slot_idx < 2:
                secondary_hosp = _HOSPITAL_KEYS[(primary_hosp_idx + 3) % len(_HOSPITAL_KEYS)]
                schedules.append(
                    ScheduleSeedSpec(
                        hospital_key=secondary_hosp,
                        day_of_week=(day_1 + 3) % 7,
                        start_time=time(9 + slot_idx, 30),
                        end_time=time(11 + slot_idx, 30),
                        fee_min_lkr=fee_base + 300,
                        fee_max_lkr=fee_base + 1100,
                        age_days=4,
                    )
                )

            doctors.append(
                DoctorSeedSpec(
                    key=key,
                    canonical_name=canonical_name,
                    title=title,
                    qualifications_text=quals,
                    primary_specialty=specialty.code,
                    secondary_specialties=secondary,
                    verification_status=v_status,
                    slmc_number=slmc_number,
                    schedules=tuple(schedules),
                )
            )

    return tuple(doctors)


FULL_SEED_DOCTORS: tuple[DoctorSeedSpec, ...] = _build_full_seed_doctors()


async def _ensure_hospital(
    session: AsyncSession,
    repo: CatalogRepository,
    spec: HospitalSeedSpec,
) -> bool:
    hospital_id = _full_seed_uuid(f"hospital.{spec.key}")
    existing = await session.get(HospitalORM, hospital_id)
    if existing is not None:
        return False
    await repo.create_hospital(
        hospital_id=hospital_id,
        name_i18n={"en": spec.name_en, "si": None, "ta": None},
        branch_name=spec.branch_name,
        address=spec.address,
        city=spec.city,
        district=spec.district,
        province=spec.province,
        latitude=spec.latitude,
        longitude=spec.longitude,
        phone=spec.phone,
        website_url=spec.website_url,
        default_booking_url=spec.default_booking_url,
        actor_user_id=None,
        reason="Full catalog seed",
    )
    return True


async def _ensure_doctor(
    session: AsyncSession,
    repo: CatalogRepository,
    spec: DoctorSeedSpec,
    *,
    ref_now: datetime,
) -> tuple[bool, int]:
    doctor_id = _full_seed_uuid(f"doctor.{spec.key}")
    created_doctor = False

    existing = await session.get(DoctorORM, doctor_id)
    if existing is None:
        specialty_codes: list[tuple[str, bool]] = [(spec.primary_specialty, True)]
        for sec in spec.secondary_specialties:
            if sec != spec.primary_specialty:
                specialty_codes.append((sec, False))

        slmc_reg_type: SlmcRegisterType | None = None
        if spec.verification_status == VerificationStatus.SPECIALIST_VERIFIED:
            slmc_reg_type = SlmcRegisterType.SPECIALIST
        elif spec.verification_status == VerificationStatus.GENERAL_VERIFIED:
            slmc_reg_type = SlmcRegisterType.GENERAL

        await repo.create_doctor(
            doctor_id=doctor_id,
            canonical_name=spec.canonical_name,
            title=spec.title,
            qualifications_text=spec.qualifications_text,
            photo_url=None,
            slmc_number=spec.slmc_number,
            slmc_register_type=slmc_reg_type,
            verification_status=VerificationStatus.UNVERIFIED_SOURCED,
            publication_status=PublicationStatus.ACTIVE,
            specialty_codes=specialty_codes,
            actor_user_id=None,
            reason="Full catalog seed",
        )
        if slmc_reg_type is not None and spec.slmc_number is not None:
            await repo.verify_doctor(
                doctor_id,
                slmc_number=spec.slmc_number,
                slmc_register_type=slmc_reg_type,
                verification_method=VerificationMethod.MANUAL_SLMC_LOOKUP,
                actor_user_id=None,
                reason="Full catalog seed verification",
            )
        created_doctor = True

    schedules_created = 0
    for sched in spec.schedules:
        hosp = _HOSPITALS_BY_KEY[sched.hospital_key]
        hospital_id = _full_seed_uuid(f"hospital.{hosp.key}")
        observed_at = ref_now - timedelta(days=sched.age_days)
        doc_slug = spec.key.replace(".", "-")
        source_url = f"{hosp.website_url}/doctors/{doc_slug}"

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
                booking_url=hosp.default_booking_url,
                consultation_notes="Channeling by appointment",
                source_id=None,
                source_label=hosp.source_label,
                source_url=source_url,
                last_observed_at=observed_at,
                is_active=True,
                actor_user_id=None,
                reason="Full catalog seed affiliation",
            )
            aff_id = aff.id
        else:
            aff_id = existing_aff.id

        existing_sched = await session.scalar(
            select(PublishedScheduleORM).where(
                PublishedScheduleORM.doctor_hospital_id == aff_id,
                PublishedScheduleORM.day_of_week == sched.day_of_week,
                PublishedScheduleORM.start_time == sched.start_time,
            )
        )
        if existing_sched is None:
            await repo.create_published_schedule(
                doctor_hospital_id=aff_id,
                day_of_week=sched.day_of_week,
                start_time=sched.start_time,
                end_time=sched.end_time,
                fee_min_lkr=sched.fee_min_lkr,
                fee_max_lkr=sched.fee_max_lkr,
                booking_url=hosp.default_booking_url,
                source_id=None,
                source_url=source_url,
                last_observed_at=observed_at,
                actor_user_id=None,
                reason="Full catalog seed schedule",
            )
            schedules_created += 1

    return created_doctor, schedules_created


async def seed_full_catalog_fixtures(
    session: AsyncSession,
    *,
    now: datetime | None = None,
) -> dict[str, int]:
    """Idempotently seed all 19 canonical specialties, 8 hospitals, and 95+ doctors."""
    ref_now = now or datetime.now(UTC)
    repo = CatalogRepository(session)
    specs_created, aliases_created = await repo.seed_canonical_specialties_and_aliases()

    hospitals_created = 0
    for hospital_spec in FULL_SEED_HOSPITALS:
        if await _ensure_hospital(session, repo, hospital_spec):
            hospitals_created += 1

    doctors_created = 0
    schedules_created = 0
    for doctor_spec in FULL_SEED_DOCTORS:
        doc_created, sched_count = await _ensure_doctor(session, repo, doctor_spec, ref_now=ref_now)
        if doc_created:
            doctors_created += 1
        schedules_created += sched_count

    return {
        "specialties_created": specs_created,
        "aliases_created": aliases_created,
        "hospitals_created": hospitals_created,
        "hospitals_total": len(FULL_SEED_HOSPITALS),
        "doctors_created": doctors_created,
        "doctors_total": len(FULL_SEED_DOCTORS),
        "schedules_created": schedules_created,
    }

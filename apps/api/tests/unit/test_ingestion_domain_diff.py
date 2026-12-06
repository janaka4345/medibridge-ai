import pytest

from app.modules.ingestion.domain.reconcile import compute_doctor_diff, compute_hospital_diff
from app.modules.ingestion.interface import validate_ingestion_startup_config
from app.shared.config import Settings


@pytest.mark.unit
def test_validate_ingestion_startup_config_fails_closed_outside_local_test() -> None:
    validate_ingestion_startup_config(Settings(app_env="local"))
    validate_ingestion_startup_config(Settings(app_env="test"))

    with pytest.raises(RuntimeError, match="INTERNAL_API_TOKEN"):
        validate_ingestion_startup_config(Settings(app_env="staging"))

    with pytest.raises(RuntimeError, match="INTERNAL_API_TOKEN"):
        validate_ingestion_startup_config(Settings(app_env="production"))

    validate_ingestion_startup_config(
        Settings(app_env="production", internal_api_token="strong-prod-secret")
    )


@pytest.mark.unit
def test_compute_doctor_diff_returns_empty_on_zero_diff() -> None:
    diff = compute_doctor_diff(
        existing_canonical_name="Nimali Silva",
        existing_title="Dr.",
        existing_qualifications_text="MBBS, MD",
        existing_photo_url=None,
        existing_slmc_number=None,
        existing_specialty_codes=("cardiology", "general_medicine"),
        proposed_payload={
            "canonical_name": "Nimali Silva",
            "title": "Dr.",
            "qualifications_raw": "MBBS, MD",
            "photo_url": None,
            "slmc_number": None,
        },
        resolved_specialty_codes=("general_medicine", "cardiology"),
    )
    assert diff == {}


@pytest.mark.unit
def test_compute_doctor_diff_detects_field_and_specialty_changes() -> None:
    diff = compute_doctor_diff(
        existing_canonical_name="Kamal Perera",
        existing_title="Dr.",
        existing_qualifications_text="MBBS",
        existing_photo_url=None,
        existing_slmc_number="SLMC-10001",
        existing_specialty_codes=("cardiology",),
        proposed_payload={
            "canonical_name": "Kamal Perera",
            "title": "Prof.",
            "qualifications_raw": "MBBS, MD, FRCP",
            "photo_url": "https://example.org/kamal.jpg",
            "slmc_number": "SLMC-10001",
        },
        resolved_specialty_codes=("cardiology", "general_medicine"),
    )
    assert set(diff.keys()) == {"title", "qualifications_text", "photo_url", "specialty_codes"}
    assert diff["title"] == {"before": "Dr.", "after": "Prof."}


@pytest.mark.unit
def test_compute_hospital_diff_detects_address_and_phone_changes() -> None:
    diff = compute_hospital_diff(
        existing_name_en="Asiri Central Hospital",
        existing_branch_name="Central",
        existing_address="114 Norris Canal Rd",
        existing_city="Colombo",
        existing_district="Colombo",
        existing_phone="+94 11 466 5500",
        existing_website_url="https://asirihealth.com/central-home",
        existing_default_booking_url="https://asirihealth.com/doctor-appointment",
        proposed_payload={
            "hospital_name": "Asiri Central Hospital",
            "branch_name": "Central",
            "address": "114 Norris Canal Rd, Colombo 10",
            "phone": "+94 11 466 5501",
        },
    )
    assert set(diff.keys()) == {"address", "phone"}

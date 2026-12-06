"""Deterministic offline eval suite (`pytest -m eval`) over discovery_golden.json (ADR-0005)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.discovery.interface import (
    CanonicalSpecialtyOption,
    FakeModelProvider,
    ModelProviderTimeoutError,
    SafetyInterfaceGateway,
    ShortlistCardPayload,
    ShortlistDoctorPayload,
    grade_assertion,
    load_golden_dataset,
    run_discovery_turn,
)
from app.modules.safety.interface import (
    ClinicalRulesetRecord,
    RulesetStatus,
    load_dev_seed_ruleset_payload,
)

GOLDEN_DATASET_PATH = (
    Path(__file__).resolve().parents[2] / "evals" / "datasets" / "discovery_golden.json"
)
GOLDEN_CASES = load_golden_dataset(GOLDEN_DATASET_PATH)

_EVAL_DOCTORS: dict[str, tuple[ShortlistDoctorPayload, ...]] = {
    "dermatology": (
        ShortlistDoctorPayload(
            doctor_id=UUID("22222222-2222-4222-8222-222222222222"),
            canonical_name="Dr. Nimali Perera",
            title="Consultant Dermatologist",
            qualifications_text="MBBS, MD (Dermatology)",
            verification_status="specialist_verified",
            verification_badge_label="SLMC Specialist Verified",
            specialty_codes=("dermatology",),
        ),
    ),
    "paediatrics": (
        ShortlistDoctorPayload(
            doctor_id=UUID("44444444-4444-4444-8444-444444444444"),
            canonical_name="Dr. Anoma Jayawardena",
            title="Consultant Paediatrician",
            qualifications_text="MBBS, MD (Paediatrics)",
            verification_status="specialist_verified",
            verification_badge_label="SLMC Specialist Verified",
            specialty_codes=("paediatrics",),
        ),
    ),
    "ent": (
        ShortlistDoctorPayload(
            doctor_id=UUID("55555555-5555-4555-8555-555555555555"),
            canonical_name="Dr. Dilshan Wijesinghe",
            title="Consultant ENT Surgeon",
            qualifications_text="MBBS, MS (ENT)",
            verification_status="specialist_verified",
            verification_badge_label="SLMC Specialist Verified",
            specialty_codes=("ent",),
        ),
    ),
    "obstetrics_gynaecology": (
        ShortlistDoctorPayload(
            doctor_id=UUID("66666666-6666-4666-8666-666666666666"),
            canonical_name="Dr. Sanduni Gunasekara",
            title="Consultant Obstetrician & Gynaecologist",
            qualifications_text="MBBS, MD (O&G)",
            verification_status="specialist_verified",
            verification_badge_label="SLMC Specialist Verified",
            specialty_codes=("obstetrics_gynaecology",),
        ),
    ),
    "general_medicine": (
        ShortlistDoctorPayload(
            doctor_id=UUID("33333333-3333-4333-8333-333333333333"),
            canonical_name="Dr. Kasun Fernando",
            title="General Physician",
            qualifications_text="MBBS",
            verification_status="general_verified",
            verification_badge_label="SLMC General Verified",
            specialty_codes=("general_medicine",),
        ),
    ),
}


class DeterministicEvalCatalogGateway:
    """Zero-network deterministic CatalogGateway backed by fixture DB UUIDs."""

    async def list_canonical_specialties(self) -> tuple[CanonicalSpecialtyOption, ...]:
        return (
            CanonicalSpecialtyOption(code="general_medicine", display_name="General Medicine"),
            CanonicalSpecialtyOption(code="cardiology", display_name="Cardiology"),
            CanonicalSpecialtyOption(code="dermatology", display_name="Dermatology"),
            CanonicalSpecialtyOption(code="paediatrics", display_name="Paediatrics"),
            CanonicalSpecialtyOption(
                code="obstetrics_gynaecology", display_name="Obstetrics & Gynaecology"
            ),
            CanonicalSpecialtyOption(code="ent", display_name="ENT"),
            CanonicalSpecialtyOption(code="orthopaedics", display_name="Orthopaedics"),
        )

    async def search_doctors(
        self,
        *,
        specialty_codes: Sequence[str],
        district: str | None = None,
        city: str | None = None,
        day_of_week: int | None = None,
        verified_only: bool = False,
        limit: int = 8,
    ) -> ShortlistCardPayload:
        seen: dict[UUID, ShortlistDoctorPayload] = {}
        for code in specialty_codes:
            for doc in _EVAL_DOCTORS.get(code, ()):
                seen[doc.doctor_id] = doc
        items = tuple(list(seen.values())[:limit])
        return ShortlistCardPayload(doctors=items, total=len(items))


def _build_dev_ruleset() -> ClinicalRulesetRecord:
    payload = load_dev_seed_ruleset_payload()
    now = datetime.now(UTC)
    return ClinicalRulesetRecord(
        id=uuid4(),
        version=payload.version,
        status=RulesetStatus.DRAFT,
        is_active=False,
        content_sha256=payload.content_sha256(),
        payload=payload,
        created_by=None,
        approved_by=None,
        change_summary="offline eval ruleset",
        created_at=now,
        updated_at=now,
        submitted_at=None,
        approved_at=None,
        activated_at=None,
        archived_at=None,
    )


def _build_provider_for_case(inputs: dict[str, Any]) -> FakeModelProvider:
    mode = inputs.get("provider_mode")
    if mode == "violate_once":
        return FakeModelProvider(violate_synthesis_count=1)
    if mode == "violate_always":
        return FakeModelProvider(violate_synthesis_count=5)
    if mode == "timeout_intake":
        return FakeModelProvider(
            raise_on_intake=ModelProviderTimeoutError("eval simulated timeout")
        )
    return FakeModelProvider()


@pytest.mark.eval
@pytest.mark.parametrize("case", GOLDEN_CASES, ids=[c["id"] for c in GOLDEN_CASES])
async def test_discovery_golden_case(case: dict[str, Any]) -> None:
    inputs = case["inputs"]
    assertions = case["outputs"]["assertions"]

    safety_gw = SafetyInterfaceGateway(ruleset=_build_dev_ruleset(), allow_draft=True)
    catalog_gw = DeterministicEvalCatalogGateway()
    provider = _build_provider_for_case(inputs)

    output = await run_discovery_turn(
        inputs,
        safety_gateway=safety_gw,
        catalog_gateway=catalog_gw,
        model_provider=provider,
    )

    failures: list[str] = []
    for assertion in assertions:
        score = grade_assertion(
            output,
            key=assertion["key"],
            comment=assertion["comment"],
        )
        if not score.passed:
            failures.append(f"{score.key}: {score.comment} (output={output.model_dump()})")

    assert not failures, f"Eval case {case['id']} failed assertions:\n" + "\n".join(failures)

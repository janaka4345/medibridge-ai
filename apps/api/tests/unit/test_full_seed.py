"""Unit tests for the full catalog seed dataset and fail-closed environment guards."""

from __future__ import annotations

from collections import Counter

import pytest

from app.cli.seed_full import assert_full_seed_allowed
from app.modules.catalog.domain.models import VerificationStatus
from app.modules.catalog.domain.rules import CANONICAL_SPECIALTIES
from app.modules.catalog.infrastructure.full_seed import (
    FULL_SEED_DOCTORS,
    FULL_SEED_HOSPITALS,
)
from app.shared.config import Settings


@pytest.mark.unit
def test_full_seed_has_at_least_five_doctors_per_canonical_specialty() -> None:
    """Every canonical specialty category must have at least 5 primary doctor records."""
    counts = Counter(doc.primary_specialty for doc in FULL_SEED_DOCTORS)
    canonical_codes = {s.code for s in CANONICAL_SPECIALTIES}

    assert set(counts.keys()) == canonical_codes
    for code in canonical_codes:
        assert counts[code] >= 5, f"Specialty {code!r} only has {counts[code]} doctors"
    assert len(FULL_SEED_DOCTORS) >= len(canonical_codes) * 5


@pytest.mark.unit
def test_full_seed_dataset_invariants() -> None:
    """Validate unique keys/SLMC numbers, title lengths, hospital refs, and schedule bounds."""
    hospital_keys = {h.key for h in FULL_SEED_HOSPITALS}
    canonical_codes = {s.code for s in CANONICAL_SPECIALTIES}
    seen_doc_keys: set[str] = set()
    seen_slmc: set[str] = set()

    for doc in FULL_SEED_DOCTORS:
        assert doc.key not in seen_doc_keys
        seen_doc_keys.add(doc.key)

        assert len(doc.title) <= 64
        assert doc.primary_specialty in canonical_codes
        for sec in doc.secondary_specialties:
            assert sec in canonical_codes

        if doc.verification_status in (
            VerificationStatus.SPECIALIST_VERIFIED,
            VerificationStatus.GENERAL_VERIFIED,
        ):
            assert doc.slmc_number is not None
            assert doc.slmc_number not in seen_slmc
            seen_slmc.add(doc.slmc_number)
        else:
            assert doc.slmc_number is None

        assert len(doc.schedules) >= 1
        for sched in doc.schedules:
            assert sched.hospital_key in hospital_keys
            assert 0 <= sched.day_of_week <= 6
            assert sched.start_time < sched.end_time
            assert sched.fee_min_lkr <= sched.fee_max_lkr


@pytest.mark.unit
@pytest.mark.parametrize("env", ["local", "test", "dev"])
def test_full_seed_allowed_in_non_prod_envs(env: str) -> None:
    assert_full_seed_allowed(Settings(app_env=env))  # type: ignore[arg-type]


@pytest.mark.unit
@pytest.mark.parametrize("env", ["staging", "production"])
def test_full_seed_refuses_staging_and_production(env: str) -> None:
    with pytest.raises(RuntimeError, match="Refusing to run seed_full"):
        assert_full_seed_allowed(Settings(app_env=env))  # type: ignore[arg-type]

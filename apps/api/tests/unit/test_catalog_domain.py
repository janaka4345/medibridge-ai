from datetime import UTC, datetime, timedelta

import pytest

from app.modules.catalog.domain.models import (
    ScheduleFreshness,
    VerificationStatus,
)
from app.modules.catalog.domain.rules import (
    CANONICAL_SPECIALTIES,
    STARTER_SPECIALTY_ALIASES,
    classify_schedule_freshness,
    compute_suppression_tombstone_hash,
    effective_verification_status,
    normalize_name,
    verification_badge_label,
    verification_rank,
)


@pytest.mark.unit
def test_canonical_specialties_define_exact_19_v1_codes_with_general_medicine() -> None:
    codes = [spec.code for spec in CANONICAL_SPECIALTIES]
    assert len(codes) == 19
    assert len(set(codes)) == 19
    assert "general_medicine" in codes
    assert "cardiology" in codes
    assert "obstetrics_gynaecology" in codes
    assert "dental_surgery" in codes

    canonical_set = set(codes)
    for alias in STARTER_SPECIALTY_ALIASES:
        assert alias.specialty_code in canonical_set


@pytest.mark.unit
def test_schedule_freshness_thresholds_30d_and_90d() -> None:
    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)

    assert classify_schedule_freshness(now - timedelta(days=0), now) == ScheduleFreshness.FRESH
    assert classify_schedule_freshness(now - timedelta(days=30), now) == ScheduleFreshness.FRESH
    assert (
        classify_schedule_freshness(now - timedelta(days=30, seconds=1), now)
        == ScheduleFreshness.STALE
    )
    assert classify_schedule_freshness(now - timedelta(days=90), now) == ScheduleFreshness.STALE
    assert (
        classify_schedule_freshness(now - timedelta(days=90, seconds=1), now)
        == ScheduleFreshness.HIDDEN_EXPIRED
    )


@pytest.mark.unit
def test_verification_ranking_expiry_and_badge_labels() -> None:
    assert (
        verification_rank(VerificationStatus.SPECIALIST_VERIFIED)
        < verification_rank(VerificationStatus.GENERAL_VERIFIED)
        < verification_rank(VerificationStatus.UNVERIFIED_SOURCED)
        < verification_rank(VerificationStatus.VERIFICATION_EXPIRED)
    )

    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    assert (
        effective_verification_status(
            VerificationStatus.SPECIALIST_VERIFIED,
            now + timedelta(days=10),
            now,
        )
        == VerificationStatus.SPECIALIST_VERIFIED
    )
    assert (
        effective_verification_status(
            VerificationStatus.SPECIALIST_VERIFIED,
            now - timedelta(seconds=1),
            now,
        )
        == VerificationStatus.VERIFICATION_EXPIRED
    )
    assert (
        effective_verification_status(
            VerificationStatus.UNVERIFIED_SOURCED,
            None,
            now,
        )
        == VerificationStatus.UNVERIFIED_SOURCED
    )

    assert (
        verification_badge_label(VerificationStatus.UNVERIFIED_SOURCED, "Durdans Hospital")
        == "Unverified — sourced from Durdans Hospital"
    )
    assert "Verified Specialist" in verification_badge_label(
        VerificationStatus.SPECIALIST_VERIFIED, None
    )


@pytest.mark.unit
def test_name_normalization_and_pdpa_tombstone_hash_are_deterministic() -> None:
    assert normalize_name("  Dr. A. B.   Perera ") == "a b perera"
    assert normalize_name("Prof. (Mrs.) Nimali Silva") == "nimali silva"

    h1 = compute_suppression_tombstone_hash("Dr. A. B. Perera", "SLMC-12345")
    h2 = compute_suppression_tombstone_hash("A B PERERA", "slmc-12345")
    h3 = compute_suppression_tombstone_hash("Dr. A. B. Perera", "SLMC-99999")
    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 64

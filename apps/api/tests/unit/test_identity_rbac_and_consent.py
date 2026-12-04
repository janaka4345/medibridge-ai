from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.modules.identity.domain.errors import (
    ConsentRequiredError,
    ContentIsolationViolationError,
    InactiveAccountError,
    RoleAuthorizationError,
    RoleSeparationViolationError,
    SelfApprovalViolationError,
)
from app.modules.identity.domain.models import (
    ActorContext,
    ConsentRecordInfo,
    GuestSessionInfo,
    IdentityUser,
    Role,
)
from app.modules.identity.domain.rbac import (
    assert_active_consent,
    assert_has_any_role,
    assert_no_self_approval,
    assert_patient_content_access,
    evaluate_consent_status,
    validate_role_set,
    validate_staff_role_transition,
)


def _make_user(role: Role = Role.PATIENT, *, is_active: bool = True) -> IdentityUser:
    now = datetime.now(UTC)
    return IdentityUser(
        id=uuid4(),
        clerk_user_id=f"user_{uuid4().hex[:8]}",
        role=role,
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.unit
def test_validate_role_set_rejects_catalog_admin_and_clinical_reviewer_together() -> None:
    with pytest.raises(RoleSeparationViolationError):
        validate_role_set({Role.PATIENT, Role.CATALOG_ADMINISTRATOR, Role.CLINICAL_REVIEWER})


@pytest.mark.unit
def test_validate_role_set_allows_patient_plus_single_staff_role() -> None:
    assert validate_role_set({Role.PATIENT}) == Role.PATIENT
    assert (
        validate_role_set({Role.PATIENT, Role.CATALOG_ADMINISTRATOR}) == Role.CATALOG_ADMINISTRATOR
    )
    assert validate_role_set({Role.PATIENT, Role.CLINICAL_REVIEWER}) == Role.CLINICAL_REVIEWER
    assert validate_role_set({Role.PATIENT, Role.PLATFORM_OPERATOR}) == Role.PLATFORM_OPERATOR


@pytest.mark.unit
def test_validate_staff_role_transition_enforces_mutual_exclusion_and_revocation_first() -> None:
    assert validate_staff_role_transition(Role.PATIENT, Role.CATALOG_ADMINISTRATOR) == "grant"
    assert validate_staff_role_transition(Role.CATALOG_ADMINISTRATOR, Role.PATIENT) == "revoke"

    with pytest.raises(RoleSeparationViolationError):
        validate_staff_role_transition(Role.CATALOG_ADMINISTRATOR, Role.CLINICAL_REVIEWER)

    with pytest.raises(RoleSeparationViolationError):
        validate_staff_role_transition(Role.CLINICAL_REVIEWER, Role.CATALOG_ADMINISTRATOR)

    with pytest.raises(RoleSeparationViolationError):
        validate_staff_role_transition(Role.CATALOG_ADMINISTRATOR, Role.PLATFORM_OPERATOR)


@pytest.mark.unit
def test_rbac_matrix_enforces_required_roles_and_active_status() -> None:
    patient = _make_user(Role.PATIENT)
    catalog_admin = _make_user(Role.CATALOG_ADMINISTRATOR)
    clinical_reviewer = _make_user(Role.CLINICAL_REVIEWER)
    inactive_admin = _make_user(Role.CATALOG_ADMINISTRATOR, is_active=False)

    assert_has_any_role(catalog_admin, {Role.CATALOG_ADMINISTRATOR})
    assert_has_any_role(catalog_admin, {Role.PATIENT})
    assert_has_any_role(clinical_reviewer, {Role.CLINICAL_REVIEWER})

    with pytest.raises(RoleAuthorizationError):
        assert_has_any_role(patient, {Role.CATALOG_ADMINISTRATOR})

    with pytest.raises(RoleAuthorizationError):
        assert_has_any_role(catalog_admin, {Role.CLINICAL_REVIEWER})

    with pytest.raises(InactiveAccountError):
        assert_has_any_role(inactive_admin, {Role.CATALOG_ADMINISTRATOR})


@pytest.mark.unit
def test_platform_operator_is_blocked_from_patient_and_clinical_content() -> None:
    operator = _make_user(Role.PLATFORM_OPERATOR)
    patient = _make_user(Role.PATIENT)
    now = datetime.now(UTC)
    guest = GuestSessionInfo(
        id=uuid4(),
        expires_at=now + timedelta(hours=24),
        transferred_to_user_id=None,
        created_at=now,
    )

    assert_patient_content_access(ActorContext(user=patient))
    assert_patient_content_access(ActorContext(guest_session=guest))

    with pytest.raises(ContentIsolationViolationError):
        assert_patient_content_access(ActorContext(user=operator))


@pytest.mark.unit
def test_no_self_approval_rejects_same_actor_and_allows_distinct_approver() -> None:
    creator_id = uuid4()
    reviewer_id = uuid4()

    assert_no_self_approval(created_by=creator_id, approved_by=reviewer_id)

    with pytest.raises(SelfApprovalViolationError):
        assert_no_self_approval(created_by=creator_id, approved_by=creator_id)


@pytest.mark.unit
def test_consent_version_gate_requires_matching_active_version_and_both_flags() -> None:
    now = datetime.now(UTC)
    stale = ConsentRecordInfo(
        id=uuid4(),
        user_id=uuid4(),
        guest_session_id=None,
        consent_version="2026-01-01",
        disclaimer_accepted=True,
        health_context_accepted=True,
        accepted_at=now,
    )
    incomplete = ConsentRecordInfo(
        id=uuid4(),
        user_id=uuid4(),
        guest_session_id=None,
        consent_version="2026-12-01",
        disclaimer_accepted=True,
        health_context_accepted=False,
        accepted_at=now,
    )
    valid = ConsentRecordInfo(
        id=uuid4(),
        user_id=uuid4(),
        guest_session_id=None,
        consent_version="2026-12-01",
        disclaimer_accepted=True,
        health_context_accepted=True,
        accepted_at=now,
    )

    assert evaluate_consent_status("2026-12-01", None).is_accepted is False
    assert evaluate_consent_status("2026-12-01", stale).is_accepted is False
    assert evaluate_consent_status("2026-12-01", incomplete).is_accepted is False
    assert evaluate_consent_status("2026-12-01", valid).is_accepted is True

    with pytest.raises(ConsentRequiredError):
        assert_active_consent("2026-12-01", None)

    with pytest.raises(ConsentRequiredError):
        assert_active_consent("2026-12-01", stale)

    status = assert_active_consent("2026-12-01", valid)
    assert status.is_accepted is True
    assert status.accepted_version == "2026-12-01"

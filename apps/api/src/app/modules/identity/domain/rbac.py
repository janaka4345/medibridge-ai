from collections.abc import Iterable
from uuid import UUID

from app.modules.identity.domain.errors import (
    AuthenticationFailedError,
    ConsentRequiredError,
    ContentIsolationViolationError,
    InactiveAccountError,
    RoleAuthorizationError,
    RoleSeparationViolationError,
    SelfApprovalViolationError,
)
from app.modules.identity.domain.models import (
    STAFF_ROLES,
    ActorContext,
    ConsentRecordInfo,
    ConsentStatus,
    IdentityUser,
    Role,
    RoleAuditAction,
)


def validate_role_set(roles: Iterable[Role]) -> Role:
    """Validate role cardinality and Catalog Administrator ⊥ Clinical Reviewer exclusion."""
    role_set = frozenset(roles)
    if Role.CATALOG_ADMINISTRATOR in role_set and Role.CLINICAL_REVIEWER in role_set:
        raise RoleSeparationViolationError(
            "A user cannot simultaneously hold Catalog Administrator and Clinical Reviewer roles."
        )

    staff = role_set.intersection(STAFF_ROLES)
    if len(staff) > 1:
        raise RoleSeparationViolationError(
            "A user may hold Patient alongside at most one staff role."
        )

    return next(iter(staff), Role.PATIENT)


def validate_staff_role_transition(current_role: Role, target_role: Role) -> RoleAuditAction:
    """Validate a staff role grant or revocation and return the audit action."""
    if current_role == target_role:
        raise RoleSeparationViolationError(f"User already holds role '{target_role.value}'.")

    if target_role == Role.PATIENT:
        return RoleAuditAction.REVOKE

    if current_role == Role.PATIENT:
        return RoleAuditAction.GRANT

    if {current_role, target_role} == {Role.CATALOG_ADMINISTRATOR, Role.CLINICAL_REVIEWER}:
        raise RoleSeparationViolationError(
            "Catalog Administrator and Clinical Reviewer are mutually exclusive; "
            "revoke the current staff role before granting a different one."
        )

    raise RoleSeparationViolationError(
        "A user may hold at most one staff role; revoke the current staff role first."
    )


def assert_has_any_role(user: IdentityUser, allowed_roles: Iterable[Role]) -> None:
    if not user.is_active:
        raise InactiveAccountError("User account is deactivated.")

    allowed = frozenset(allowed_roles)
    if not user.roles.intersection(allowed):
        raise RoleAuthorizationError("User does not have the required role for this action.")


def assert_patient_content_access(actor: ActorContext) -> None:
    """Block Platform Operator from patient and clinical content endpoints."""
    if actor.user is not None:
        if not actor.user.is_active:
            raise InactiveAccountError("User account is deactivated.")
        if actor.user.role == Role.PLATFORM_OPERATOR:
            raise ContentIsolationViolationError(
                "Platform Operator accounts are excluded from patient and clinical content."
            )
        return

    if actor.guest_session is not None:
        if actor.guest_session.is_expired():
            raise AuthenticationFailedError("Guest Session has expired.")
        return

    raise AuthenticationFailedError("Authentication or an active Guest Session is required.")


def assert_no_self_approval(created_by: UUID, approved_by: UUID) -> None:
    if created_by == approved_by:
        raise SelfApprovalViolationError(
            "Separation of duties requires approved_by to differ from created_by."
        )


def evaluate_consent_status(
    active_version: str,
    latest_record: ConsentRecordInfo | None,
) -> ConsentStatus:
    if latest_record is None:
        return ConsentStatus(
            active_version=active_version,
            accepted_version=None,
            is_accepted=False,
            accepted_at=None,
        )

    is_accepted = (
        latest_record.consent_version == active_version
        and latest_record.disclaimer_accepted
        and latest_record.health_context_accepted
    )
    return ConsentStatus(
        active_version=active_version,
        accepted_version=latest_record.consent_version if is_accepted else None,
        is_accepted=is_accepted,
        accepted_at=latest_record.accepted_at if is_accepted else None,
    )


def assert_active_consent(
    active_version: str,
    latest_record: ConsentRecordInfo | None,
) -> ConsentStatus:
    status = evaluate_consent_status(active_version, latest_record)
    if not status.is_accepted:
        raise ConsentRequiredError(
            f"Active Consent Record version '{active_version}' is required before proceeding."
        )
    return status

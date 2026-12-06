"""Public facade for the identity module (ADR-0001)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.application.ports import (
    AuthVerifier,
    GuestThreadPurgeHook,
    UserDeactivatedHook,
    VerifiedTokenClaims,
)
from app.modules.identity.domain.errors import (
    ConsentRequiredError,
    ContentIsolationViolationError,
    IdentityDomainError,
    RoleAuthorizationError,
    RoleSeparationViolationError,
    SelfApprovalViolationError,
)
from app.modules.identity.domain.models import (
    ActorContext,
    ConsentRecordInfo,
    ConsentStatus,
    GuestSessionInfo,
    IdentityUser,
    Role,
    RoleAuditAction,
    RoleAuditEntry,
)
from app.modules.identity.domain.rbac import assert_no_self_approval
from app.modules.identity.infrastructure.auth_verifiers import build_auth_verifier
from app.modules.identity.infrastructure.guest_purge import (
    clear_guest_purge_hooks,
    purge_expired_guest_sessions,
    register_guest_purge_hook,
    run_guest_purge_loop,
)
from app.modules.identity.infrastructure.hooks import (
    clear_user_deactivated_hooks,
    register_user_deactivated_hook,
)
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.presentation.dependencies import (
    get_current_actor,
    get_current_user,
    require_active_consent,
    require_patient_content_access,
    require_roles,
)
from app.modules.identity.presentation.routes import router as identity_router
from app.shared.config import Settings


def validate_identity_startup_config(settings: Settings) -> None:
    """Fail closed at startup if insecure auth configuration is enabled outside local/test."""
    build_auth_verifier(settings)


async def ensure_user_role(
    session: AsyncSession,
    *,
    clerk_user_id: str,
    role: Role,
    reason: str,
) -> bool:
    """Idempotently provision a user by Clerk ID and ensure they hold the given role.

    Returns True if the role was changed, False if the user already held it.
    """
    repo = IdentityRepository(session)
    user = await repo.get_or_provision_user(clerk_user_id)
    if user.role == role:
        return False
    await repo.assign_role(
        actor_user_id=None,
        target_user_id=user.id,
        new_role=role,
        reason=reason,
    )
    return True


__all__ = [
    "ActorContext",
    "AuthVerifier",
    "ConsentRecordInfo",
    "ConsentRequiredError",
    "ConsentStatus",
    "ContentIsolationViolationError",
    "GuestSessionInfo",
    "GuestThreadPurgeHook",
    "IdentityDomainError",
    "IdentityUser",
    "Role",
    "RoleAuditAction",
    "RoleAuditEntry",
    "RoleAuthorizationError",
    "RoleSeparationViolationError",
    "SelfApprovalViolationError",
    "UserDeactivatedHook",
    "VerifiedTokenClaims",
    "assert_no_self_approval",
    "clear_guest_purge_hooks",
    "clear_user_deactivated_hooks",
    "ensure_user_role",
    "get_current_actor",
    "get_current_user",
    "identity_router",
    "purge_expired_guest_sessions",
    "register_guest_purge_hook",
    "register_user_deactivated_hook",
    "require_active_consent",
    "require_patient_content_access",
    "require_roles",
    "run_guest_purge_loop",
    "validate_identity_startup_config",
]

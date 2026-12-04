from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.application.ports import AuthVerifier
from app.modules.identity.domain.errors import (
    AuthenticationFailedError,
    ConsentRequiredError,
    ContentIsolationViolationError,
    InactiveAccountError,
    RoleAuthorizationError,
)
from app.modules.identity.domain.models import ActorContext, IdentityUser, Role
from app.modules.identity.domain.rbac import (
    assert_active_consent,
    assert_has_any_role,
    assert_patient_content_access,
)
from app.modules.identity.infrastructure.auth_verifiers import build_auth_verifier
from app.modules.identity.infrastructure.repository import IdentityRepository
from app.modules.identity.infrastructure.security import GUEST_COOKIE_NAME, GuestCookieSigner
from app.shared.config import Settings, get_settings
from app.shared.db.session import get_async_db
from app.shared.exceptions import AppError, ForbiddenError, UnauthorizedError


def get_auth_verifier(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthVerifier:
    return build_auth_verifier(settings)


def get_guest_cookie_signer(
    settings: Annotated[Settings, Depends(get_settings)],
) -> GuestCookieSigner:
    return GuestCookieSigner(settings.guest_cookie_signing_key)


def get_identity_repository(
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> IdentityRepository:
    return IdentityRepository(db)


async def get_current_actor(
    request: Request,
    auth_verifier: Annotated[AuthVerifier, Depends(get_auth_verifier)],
    guest_signer: Annotated[GuestCookieSigner, Depends(get_guest_cookie_signer)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
) -> ActorContext:
    try:
        claims = await auth_verifier.verify_request(
            request.headers.get("authorization"),
            request.headers,
        )
    except AuthenticationFailedError as exc:
        raise UnauthorizedError(str(exc)) from exc

    if claims is not None:
        user = await repo.get_or_provision_user(claims.clerk_user_id)
        if not user.is_active:
            raise ForbiddenError("User account is deactivated.")
        return ActorContext(user=user)

    guest_cookie = request.cookies.get(GUEST_COOKIE_NAME)
    if guest_cookie:
        session_id = guest_signer.verify(guest_cookie)
        if session_id is not None:
            token_hash = guest_signer.hash_token(guest_cookie)
            guest_session = await repo.get_active_guest_session(
                session_id=session_id,
                token_hash=token_hash,
            )
            if guest_session is not None:
                return ActorContext(guest_session=guest_session)

    return ActorContext()


async def get_current_user(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
) -> IdentityUser:
    if actor.user is None:
        raise UnauthorizedError("Authentication is required.")
    return actor.user


def require_roles(
    *allowed_roles: Role,
) -> Callable[[IdentityUser], Coroutine[Any, Any, IdentityUser]]:
    async def _checker(
        user: Annotated[IdentityUser, Depends(get_current_user)],
    ) -> IdentityUser:
        try:
            assert_has_any_role(user, allowed_roles)
        except (InactiveAccountError, RoleAuthorizationError) as exc:
            raise ForbiddenError(str(exc)) from exc
        return user

    return _checker


async def require_patient_content_access(
    actor: Annotated[ActorContext, Depends(get_current_actor)],
) -> ActorContext:
    try:
        assert_patient_content_access(actor)
    except (ContentIsolationViolationError, InactiveAccountError) as exc:
        raise ForbiddenError(str(exc)) from exc
    except AuthenticationFailedError as exc:
        raise UnauthorizedError(str(exc)) from exc
    return actor


async def require_active_consent(
    actor: Annotated[ActorContext, Depends(require_patient_content_access)],
    repo: Annotated[IdentityRepository, Depends(get_identity_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ActorContext:
    latest = await repo.get_latest_consent(
        user_id=actor.user.id if actor.user is not None else None,
        guest_session_id=actor.guest_session.id if actor.guest_session is not None else None,
    )
    try:
        assert_active_consent(settings.active_consent_version, latest)
    except ConsentRequiredError as exc:
        raise AppError(str(exc), status_code=status.HTTP_428_PRECONDITION_REQUIRED) from exc
    return actor

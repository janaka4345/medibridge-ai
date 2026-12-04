from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class VerifiedTokenClaims:
    clerk_user_id: str
    issuer: str | None = None
    authorized_party: str | None = None


class AuthVerifier(Protocol):
    async def verify_request(
        self,
        authorization_header: str | None,
        headers: Mapping[str, str],
    ) -> VerifiedTokenClaims | None:
        """Verify incoming auth credentials.

        Returns None when no auth credentials are present, or VerifiedTokenClaims when valid.
        Raises AuthenticationFailedError if credentials are present but invalid.
        """
        ...


GuestThreadPurgeHook = Callable[[Sequence[UUID]], Awaitable[None]]
UserDeactivatedHook = Callable[[UUID], Awaitable[None]]

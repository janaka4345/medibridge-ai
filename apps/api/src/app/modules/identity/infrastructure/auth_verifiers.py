import asyncio
from collections.abc import Mapping
from typing import Any

import jwt
from jwt import PyJWKClient

from app.modules.identity.application.ports import AuthVerifier, VerifiedTokenClaims
from app.modules.identity.domain.errors import AuthenticationFailedError
from app.shared.config import Settings

ALLOWED_TEST_AUTH_ENVS: frozenset[str] = frozenset({"local", "test"})


class ClerkJwksAuthVerifier:
    """Verifies Clerk RS256 JWTs locally against Clerk's cached JWKS endpoint."""

    def __init__(
        self,
        jwks_url: str,
        *,
        issuer: str | None = None,
        authorized_parties: tuple[str, ...] = (),
        jwk_client: Any | None = None,
    ) -> None:
        self._jwks_url = jwks_url
        self._issuer = issuer or None
        self._authorized_parties = tuple(p for p in authorized_parties if p)
        self._jwk_client = jwk_client or (
            PyJWKClient(jwks_url, cache_keys=True, lifespan=3600) if jwks_url else None
        )

    def _decode_token(self, token: str) -> dict[str, Any]:
        if self._jwk_client is None:
            raise AuthenticationFailedError("Clerk JWKS URL is not configured.")

        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(token)
            decoded: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self._issuer,
                options={
                    "require": ["exp", "sub"],
                    "verify_aud": False,
                    "verify_iss": self._issuer is not None,
                },
            )
        except Exception as exc:
            raise AuthenticationFailedError("Invalid or expired authentication token.") from exc

        azp = decoded.get("azp")
        if self._authorized_parties and azp not in self._authorized_parties:
            raise AuthenticationFailedError("Token authorized party (azp) is not permitted.")

        sub = decoded.get("sub")
        if not isinstance(sub, str) or not sub.strip():
            raise AuthenticationFailedError("Token subject (sub) is missing.")

        return decoded

    async def verify_request(
        self,
        authorization_header: str | None,
        headers: Mapping[str, str],
    ) -> VerifiedTokenClaims | None:
        _ = headers
        if not authorization_header:
            return None

        scheme, _, token = authorization_header.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise AuthenticationFailedError("Authorization header must use Bearer scheme.")

        decoded = await asyncio.to_thread(self._decode_token, token.strip())
        return VerifiedTokenClaims(
            clerk_user_id=str(decoded["sub"]),
            issuer=decoded.get("iss"),
            authorized_party=decoded.get("azp"),
        )


class TestHeaderAuthVerifier:
    """Deterministic header-based auth verifier strictly limited to local/test environments."""

    __test__ = False

    def __init__(self, app_env: str, header_name: str = "x-test-clerk-user-id") -> None:
        if app_env not in ALLOWED_TEST_AUTH_ENVS:
            raise RuntimeError(
                f"TestHeaderAuthVerifier is forbidden in APP_ENV={app_env!r}; "
                "allowed only in 'local' or 'test'."
            )
        self._header_name = header_name.lower()

    async def verify_request(
        self,
        authorization_header: str | None,
        headers: Mapping[str, str],
    ) -> VerifiedTokenClaims | None:
        _ = authorization_header
        for key, value in headers.items():
            if key.lower() == self._header_name:
                cleaned = value.strip()
                if cleaned:
                    return VerifiedTokenClaims(clerk_user_id=cleaned)
        return None


def build_auth_verifier(settings: Settings) -> AuthVerifier:
    if settings.auth_mode == "test":
        return TestHeaderAuthVerifier(app_env=settings.app_env)
    return ClerkJwksAuthVerifier(
        jwks_url=settings.clerk_jwks_url,
        issuer=settings.clerk_issuer or None,
        authorized_parties=tuple(settings.clerk_authorized_party_list),
    )

import base64
import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.modules.identity.domain.errors import (
    AuthenticationFailedError,
    InvalidWebhookSignatureError,
)
from app.modules.identity.infrastructure.auth_verifiers import (
    ClerkJwksAuthVerifier,
    TestHeaderAuthVerifier,
)
from app.modules.identity.infrastructure.security import (
    GuestCookieSigner,
    SvixSignatureVerifier,
)


def _generate_rsa_keypair() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


class _StaticSigningKey:
    def __init__(self, key: rsa.RSAPublicKey) -> None:
        self.key = key


class _StaticJwkClient:
    def __init__(self, public_key: rsa.RSAPublicKey) -> None:
        self._key = _StaticSigningKey(public_key)

    def get_signing_key_from_jwt(self, _token: str) -> Any:
        return self._key


@pytest.mark.unit
@pytest.mark.parametrize("env", ["dev", "staging", "production"])
def test_test_header_auth_verifier_fails_closed_outside_local_and_test(env: str) -> None:
    with pytest.raises(RuntimeError, match="forbidden"):
        TestHeaderAuthVerifier(app_env=env)


@pytest.mark.unit
@pytest.mark.parametrize("env", ["dev", "staging", "production"])
def test_startup_validation_fails_closed_when_auth_mode_test_outside_local_and_test(
    env: str,
) -> None:
    from app.modules.identity.interface import validate_identity_startup_config
    from app.shared.config import Settings

    settings = Settings(app_env=env, auth_mode="test")  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="forbidden"):
        validate_identity_startup_config(settings)


@pytest.mark.unit
async def test_test_header_auth_verifier_extracts_clerk_user_id_in_local_and_test() -> None:
    verifier = TestHeaderAuthVerifier(app_env="test")

    assert await verifier.verify_request(None, {}) is None

    claims = await verifier.verify_request(None, {"X-Test-Clerk-User-Id": "user_test_123"})
    assert claims is not None
    assert claims.clerk_user_id == "user_test_123"


@pytest.mark.unit
async def test_clerk_jwks_verifier_validates_rs256_iss_exp_and_azp() -> None:
    private_key, public_key = _generate_rsa_keypair()
    verifier = ClerkJwksAuthVerifier(
        jwks_url="https://example.clerk.accounts.dev/.well-known/jwks.json",
        issuer="https://example.clerk.accounts.dev",
        authorized_parties=("http://localhost:3000",),
        jwk_client=_StaticJwkClient(public_key),
    )

    now = datetime.now(UTC)
    valid_token = jwt.encode(
        {
            "sub": "user_clerk_abc",
            "iss": "https://example.clerk.accounts.dev",
            "azp": "http://localhost:3000",
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )

    claims = await verifier.verify_request(f"Bearer {valid_token}", {})
    assert claims is not None
    assert claims.clerk_user_id == "user_clerk_abc"
    assert claims.authorized_party == "http://localhost:3000"

    assert await verifier.verify_request(None, {}) is None

    expired_token = jwt.encode(
        {
            "sub": "user_clerk_abc",
            "iss": "https://example.clerk.accounts.dev",
            "azp": "http://localhost:3000",
            "exp": int((now - timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(AuthenticationFailedError):
        await verifier.verify_request(f"Bearer {expired_token}", {})

    bad_azp_token = jwt.encode(
        {
            "sub": "user_clerk_abc",
            "iss": "https://example.clerk.accounts.dev",
            "azp": "https://evil.example.com",
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(AuthenticationFailedError):
        await verifier.verify_request(f"Bearer {bad_azp_token}", {})

    bad_iss_token = jwt.encode(
        {
            "sub": "user_clerk_abc",
            "iss": "https://other.issuer.example",
            "azp": "http://localhost:3000",
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )
    with pytest.raises(AuthenticationFailedError):
        await verifier.verify_request(f"Bearer {bad_iss_token}", {})


@pytest.mark.unit
async def test_clerk_jwks_verifier_fails_closed_when_issuer_or_azp_unconfigured() -> None:
    private_key, public_key = _generate_rsa_keypair()
    token = jwt.encode(
        {
            "sub": "user_clerk_abc",
            "iss": "https://example.clerk.accounts.dev",
            "azp": "http://localhost:3000",
            "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
    )

    no_azp_verifier = ClerkJwksAuthVerifier(
        jwks_url="https://example.clerk.accounts.dev/.well-known/jwks.json",
        authorized_parties=(),
        jwk_client=_StaticJwkClient(public_key),
    )
    with pytest.raises(AuthenticationFailedError, match="azp"):
        await no_azp_verifier.verify_request(f"Bearer {token}", {})

    no_iss_verifier = ClerkJwksAuthVerifier(
        jwks_url="https://example.clerk.accounts.dev/custom-keys",
        issuer=None,
        authorized_parties=("http://localhost:3000",),
        jwk_client=_StaticJwkClient(public_key),
    )
    with pytest.raises(AuthenticationFailedError, match="iss"):
        await no_iss_verifier.verify_request(f"Bearer {token}", {})


@pytest.mark.unit
def test_build_auth_verifier_reuses_cached_jwks_verifier_instance() -> None:
    from app.modules.identity.infrastructure.auth_verifiers import build_auth_verifier
    from app.shared.config import Settings

    settings = Settings(
        app_env="test",
        auth_mode="clerk",
        clerk_jwks_url="https://example.clerk.accounts.dev/.well-known/jwks.json",
        clerk_issuer="https://example.clerk.accounts.dev",
        clerk_authorized_parties="http://localhost:3000",
    )
    first = build_auth_verifier(settings)
    second = build_auth_verifier(settings)
    assert first is second


@pytest.mark.unit
def test_guest_cookie_signer_signs_verifies_and_rejects_tampering() -> None:
    signer = GuestCookieSigner("super-secret-signing-key-at-least-32-chars")
    session_id = uuid4()

    cookie_value = signer.sign(session_id)
    assert signer.verify(cookie_value) == session_id
    assert signer.verify(f"{cookie_value}tampered") is None
    assert signer.verify("not-a-valid-cookie") is None

    other_signer = GuestCookieSigner("different-signing-key-at-least-32-chars")
    assert other_signer.verify(cookie_value) is None


@pytest.mark.unit
def test_svix_signature_verifier_validates_signature_and_replay_window() -> None:
    raw_secret = b"test_webhook_secret_32_bytes_key"
    secret = "whsec_" + base64.b64encode(raw_secret).decode("ascii")
    verifier = SvixSignatureVerifier(webhook_secret=secret, tolerance_seconds=300)

    now = datetime(2026, 12, 4, 12, 0, 0, tzinfo=UTC)
    svix_id = "msg_2abc123"
    svix_ts = str(int(now.timestamp()))
    payload = b'{"type":"user.deleted","data":{"id":"user_123"}}'
    signed_content = f"{svix_id}.{svix_ts}.".encode() + payload
    sig = base64.b64encode(hmac.new(raw_secret, signed_content, hashlib.sha256).digest()).decode(
        "ascii"
    )

    headers = {
        "svix-id": svix_id,
        "svix-timestamp": svix_ts,
        "svix-signature": f"v1,{sig}",
    }
    verifier.verify(payload, headers, now=now)

    with pytest.raises(InvalidWebhookSignatureError):
        verifier.verify(b'{"tampered":true}', headers, now=now)

    stale_now = now + timedelta(minutes=10)
    with pytest.raises(InvalidWebhookSignatureError):
        verifier.verify(payload, headers, now=stale_now)

    with pytest.raises(InvalidWebhookSignatureError):
        verifier.verify(payload, {"svix-id": svix_id}, now=now)


@pytest.mark.unit
def test_build_auth_verifier_derives_jwks_and_issuer_from_publishable_key() -> None:
    from app.modules.identity.infrastructure.auth_verifiers import build_auth_verifier
    from app.shared.config import Settings

    encoded_domain = base64.b64encode(b"example.clerk.accounts.dev$").decode("ascii")
    settings = Settings(
        app_env="local",
        auth_mode="clerk",
        clerk_publishable_key=f"pk_test_{encoded_domain}",
        clerk_jwks_url="",
        clerk_issuer="",
    )

    verifier = build_auth_verifier(settings)
    assert isinstance(verifier, ClerkJwksAuthVerifier)
    assert verifier._jwks_url == "https://example.clerk.accounts.dev/.well-known/jwks.json"
    assert verifier._issuer == "https://example.clerk.accounts.dev"
    assert verifier._jwk_client is not None


@pytest.mark.unit
def test_build_auth_verifier_prefers_explicit_jwks_and_fails_closed_on_malformed_key() -> None:
    from app.modules.identity.infrastructure.auth_verifiers import build_auth_verifier
    from app.shared.config import Settings

    encoded_domain = base64.b64encode(b"derived.clerk.accounts.dev$").decode("ascii")
    explicit_settings = Settings(
        app_env="local",
        auth_mode="clerk",
        clerk_publishable_key=f"pk_test_{encoded_domain}",
        clerk_jwks_url="https://custom.clerk.example/.well-known/jwks.json",
        clerk_issuer="https://custom.clerk.example",
    )
    explicit_verifier = build_auth_verifier(explicit_settings)
    assert isinstance(explicit_verifier, ClerkJwksAuthVerifier)
    assert explicit_verifier._jwks_url == "https://custom.clerk.example/.well-known/jwks.json"
    assert explicit_verifier._issuer == "https://custom.clerk.example"

    malformed_settings = Settings(
        app_env="local",
        auth_mode="clerk",
        clerk_publishable_key="not-a-valid-key",
        clerk_jwks_url="",
        clerk_issuer="",
    )
    malformed_verifier = build_auth_verifier(malformed_settings)
    assert isinstance(malformed_verifier, ClerkJwksAuthVerifier)
    assert malformed_verifier._jwks_url == ""
    assert malformed_verifier._jwk_client is None

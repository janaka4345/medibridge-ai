import base64
import hashlib
import hmac
from collections.abc import Mapping
from datetime import UTC, datetime
from uuid import UUID

from app.modules.identity.domain.errors import InvalidWebhookSignatureError

GUEST_COOKIE_NAME = "mb_guest_session"


class GuestCookieSigner:
    """HMAC-SHA256 signer and verifier for HTTP-only mb_guest_session cookies."""

    def __init__(self, signing_key: str) -> None:
        if not signing_key or len(signing_key) < 16:
            raise ValueError("GUEST_COOKIE_SIGNING_KEY must be at least 16 characters.")
        self._key = signing_key.encode("utf-8")

    def sign(self, session_id: UUID) -> str:
        payload = str(session_id)
        digest = hmac.new(self._key, payload.encode("utf-8"), hashlib.sha256).digest()
        sig = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return f"{payload}.{sig}"

    def verify(self, cookie_value: str) -> UUID | None:
        if not cookie_value or "." not in cookie_value:
            return None

        payload, _, provided_sig = cookie_value.partition(".")
        if not payload or not provided_sig:
            return None

        try:
            session_id = UUID(payload)
        except ValueError:
            return None

        expected_cookie = self.sign(session_id)
        _, _, expected_sig = expected_cookie.partition(".")
        if not hmac.compare_digest(provided_sig, expected_sig):
            return None
        return session_id

    @staticmethod
    def hash_token(cookie_value: str) -> str:
        return hashlib.sha256(cookie_value.encode("utf-8")).hexdigest()


class SvixSignatureVerifier:
    """Verifies Clerk/Svix webhook HMAC-SHA256 signatures and replay window."""

    def __init__(self, webhook_secret: str, *, tolerance_seconds: int = 300) -> None:
        if not webhook_secret:
            raise ValueError("CLERK_WEBHOOK_SECRET is required to verify Clerk webhooks.")
        secret_body = (
            webhook_secret[len("whsec_") :]
            if webhook_secret.startswith("whsec_")
            else webhook_secret
        )
        try:
            self._secret_bytes = base64.b64decode(secret_body)
        except Exception as exc:
            raise ValueError("CLERK_WEBHOOK_SECRET is not valid base64.") from exc
        self._tolerance_seconds = tolerance_seconds

    def verify(
        self,
        payload: bytes,
        headers: Mapping[str, str],
        *,
        now: datetime | None = None,
    ) -> None:
        lowered = {k.lower(): v for k, v in headers.items()}
        svix_id = lowered.get("svix-id", "").strip()
        svix_timestamp = lowered.get("svix-timestamp", "").strip()
        svix_signature = lowered.get("svix-signature", "").strip()

        if not svix_id or not svix_timestamp or not svix_signature:
            raise InvalidWebhookSignatureError("Missing required Svix signature headers.")

        try:
            ts_int = int(svix_timestamp)
        except ValueError as exc:
            raise InvalidWebhookSignatureError("Invalid Svix timestamp header.") from exc

        reference_ts = int((now or datetime.now(UTC)).timestamp())
        if abs(reference_ts - ts_int) > self._tolerance_seconds:
            raise InvalidWebhookSignatureError("Svix webhook timestamp is outside tolerance.")

        signed_content = f"{svix_id}.{svix_timestamp}.".encode() + payload
        expected_sig = base64.b64encode(
            hmac.new(self._secret_bytes, signed_content, hashlib.sha256).digest()
        ).decode("ascii")

        for candidate in svix_signature.split():
            version, _, sig_value = candidate.partition(",")
            if version == "v1" and sig_value and hmac.compare_digest(sig_value, expected_sig):
                return

        raise InvalidWebhookSignatureError("Svix webhook signature verification failed.")

"""Unit tests verifying fail-closed production guards and structured log PII redaction."""

from __future__ import annotations

import logging

import pytest
from pydantic import ValidationError

from app.cli.seed_e2e import assert_e2e_seed_allowed
from app.modules.identity.infrastructure.auth_verifiers import TestHeaderAuthVerifier
from app.modules.identity.interface import validate_identity_startup_config
from app.modules.ingestion.interface import validate_ingestion_startup_config
from app.modules.safety.domain.errors import DraftModeNotAllowedError
from app.modules.safety.domain.governance import assert_dev_allow_draft_allowed
from app.modules.safety.interface import redact_pii, validate_safety_startup_config
from app.shared.config import Settings
from app.shared.logging import _RedactingLogFilter


@pytest.mark.unit
def test_app_env_prod_shorthand_is_rejected_fail_closed_by_settings() -> None:
    """Setting APP_ENV=prod fails closed at Settings validation rather than falling back."""
    with pytest.raises(ValidationError):
        Settings(app_env="prod")  # type: ignore[arg-type]


@pytest.mark.unit
@pytest.mark.parametrize("env", ["prod", "production"])
def test_direct_domain_and_verifier_guards_fail_closed_for_prod(env: str) -> None:
    """TestHeaderAuthVerifier and dev_allow_draft fail closed for both 'prod' and 'production'."""
    with pytest.raises(RuntimeError, match="forbidden"):
        TestHeaderAuthVerifier(app_env=env)

    with pytest.raises(DraftModeNotAllowedError):
        assert_dev_allow_draft_allowed(env, True)


@pytest.mark.unit
def test_all_startup_and_cli_guards_fail_closed_in_production() -> None:
    """In APP_ENV=production, test auth, dev_allow_draft, seed_e2e, and default token all fail."""
    with pytest.raises(RuntimeError, match="forbidden"):
        validate_identity_startup_config(Settings(app_env="production", auth_mode="test"))

    with pytest.raises(DraftModeNotAllowedError):
        validate_safety_startup_config(Settings(app_env="production", dev_allow_draft=True))

    with pytest.raises(RuntimeError, match="Refusing to run seed_e2e"):
        assert_e2e_seed_allowed(Settings(app_env="production"))

    with pytest.raises(RuntimeError, match="INTERNAL_API_TOKEN"):
        validate_ingestion_startup_config(Settings(app_env="production"))


@pytest.mark.unit
def test_redacting_log_filter_strips_pii_and_embedded_patient_messages() -> None:
    """Structured log records must never emit raw PII or <patient_message> payloads."""
    log_filter = _RedactingLogFilter(redact_pii)
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=(
            "Failed turn for Patient Name: Nimal Silva, NIC 901234567V, "
            "phone +94 77 555 1234, email nimal@example.lk, "
            "<patient_message>Sharp headache and blurred vision</patient_message>"
        ),
        args=(),
        exc_info=None,
    )

    assert log_filter.filter(record) is True
    rendered = record.getMessage()
    assert "Nimal Silva" not in rendered
    assert "901234567V" not in rendered
    assert "555 1234" not in rendered
    assert "nimal@example.lk" not in rendered
    assert "Sharp headache" not in rendered
    assert "[REDACTED_PATIENT_MESSAGE]" in rendered

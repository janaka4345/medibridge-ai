"""Unit tests for LangSmith Phase-1 tracing seam, PII redaction, and OpenAIModelProvider."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import langsmith
import pytest

from app.modules.discovery.domain.xml_isolation import generate_uuid7
from app.modules.discovery.infrastructure.fake_provider import FakeModelProvider
from app.modules.discovery.infrastructure.openai_provider import (
    OpenAIModelProvider,
    build_model_provider,
)
from app.modules.discovery.infrastructure.tracing import (
    build_agent_address,
    build_langsmith_anonymizer,
    build_trace_metadata,
    should_enable_tracing,
)
from app.modules.discovery.interface import trace_discovery_turn
from app.modules.safety.interface import redact_pii, sanitize_telemetry_payload
from app.shared.config import Settings


@pytest.mark.unit
def test_langsmith_guest_tracing_disabled_in_production_and_staging() -> None:
    prod_settings = Settings(app_env="production", langsmith_tracing=True)
    staging_settings = Settings(app_env="staging", langsmith_tracing=True)
    dev_settings = Settings(app_env="dev", langsmith_tracing=True)
    local_settings = Settings(app_env="local", langsmith_tracing=True)
    disabled_settings = Settings(app_env="dev", langsmith_tracing=False)

    # Guest tracing MUST be off outside local/dev
    assert should_enable_tracing(prod_settings, user_mode="guest") is False
    assert should_enable_tracing(staging_settings, user_mode="guest") is False
    assert should_enable_tracing(dev_settings, user_mode="guest") is True
    assert should_enable_tracing(local_settings, user_mode="guest") is True

    # Signed-in patients follow LANGSMITH_TRACING
    assert should_enable_tracing(prod_settings, user_mode="patient") is True
    assert should_enable_tracing(disabled_settings, user_mode="patient") is False


@pytest.mark.unit
def test_langsmith_anonymizer_redacts_pii_and_strips_raw_symptom_text() -> None:
    anonymizer = build_langsmith_anonymizer(
        pii_redactor=redact_pii,
        payload_sanitizer=sanitize_telemetry_payload,
    )

    payload = {
        "user_message": "My chest hurts terribly",
        "patient_message": "Raw symptom text that must not leave process",
        "summary": (
            "Patient Name: Kamal Perera, NIC 921234567V, phone +94 77 123 4567, "
            "email kamal@example.lk, Address: No. 42, Galle Road, Colombo 03"
        ),
        "nested": {
            "contact": "Call 071-234-5678 or 1990 for emergency",
            "raw_message": "Sensitive free text",
        },
    }

    redacted = anonymizer(payload)

    assert "user_message" not in redacted
    assert "patient_message" not in redacted
    assert "raw_message" not in redacted["nested"]
    assert "Kamal Perera" not in redacted["summary"]
    assert "921234567V" not in redacted["summary"]
    assert "77 123 4567" not in redacted["summary"]
    assert "kamal@example.lk" not in redacted["summary"]
    assert "Galle Road" not in redacted["summary"]
    assert "[REDACTED_NIC]" in redacted["summary"]
    assert "[REDACTED_EMAIL]" in redacted["summary"]
    assert "[REDACTED_PHONE]" in redacted["summary"]
    # Emergency shortcode 1990 must be preserved
    assert "1990" in redacted["nested"]["contact"]
    assert "071-234-5678" not in redacted["nested"]["contact"]


@pytest.mark.unit
def test_langsmith_anonymizer_strips_embedded_patient_message_xml_from_openai_messages() -> None:
    anonymizer = build_langsmith_anonymizer(
        pii_redactor=redact_pii,
        payload_sanitizer=sanitize_telemetry_payload,
    )

    payload = {
        "messages": [
            {"role": "system", "content": "You are a structured intake extractor."},
            {
                "role": "user",
                "content": (
                    "Previous intake: null\n"
                    "<patient_message>Severe crushing chest pain radiating to left arm, "
                    "NIC 921234567V</patient_message>"
                ),
            },
        ],
    }

    redacted = anonymizer(payload)
    user_content = redacted["messages"][1]["content"]
    assert "crushing chest pain" not in user_content
    assert "921234567V" not in user_content
    assert "[REDACTED_PATIENT_MESSAGE]" in user_content


@pytest.mark.unit
def test_langsmith_agent_address_and_stable_metadata() -> None:
    settings = Settings(
        app_env="dev",
        app_version="0.1.0",
        langsmith_agent_id="medibridge-discovery",
        langsmith_agent_environment="development",
    )
    address = build_agent_address(settings)
    assert address == {
        "kind": "AGENT",
        "id": "medibridge-discovery",
        "environment": "DEVELOPMENT",
    }

    thread_id = str(generate_uuid7())
    meta = build_trace_metadata(
        thread_id=thread_id,
        app_version=settings.app_version,
        ruleset_version="0.1.0-dev",
        safety_outcome="routine",
        user_mode="patient",
        model_profile="default",
    )
    assert meta == {
        "thread_id": thread_id,
        "app_version": "0.1.0",
        "ruleset_version": "0.1.0-dev",
        "safety_outcome": "routine",
        "user_mode": "patient",
        "model_profile": "default",
    }


@pytest.mark.unit
def test_build_model_provider_selects_fake_in_test_and_openai_when_configured() -> None:
    test_settings = Settings(app_env="test", openai_api_key="sk-test-ignored")
    assert isinstance(build_model_provider(test_settings), FakeModelProvider)

    unconfigured_dev = Settings(app_env="dev", openai_api_key="")
    assert isinstance(build_model_provider(unconfigured_dev), FakeModelProvider)

    configured_dev = Settings(
        app_env="dev",
        openai_api_key="sk-live-key",
        openai_model_intake="gpt-4.1-mini",
        openai_model_synthesis="gpt-4o-mini",
    )
    provider = build_model_provider(configured_dev)
    assert isinstance(provider, OpenAIModelProvider)


@pytest.mark.unit
def test_trace_discovery_turn_emits_redacted_runs_and_blocks_prod_guest() -> None:
    captured_payloads: list[str] = []

    def _fake_request(method: str, url: str, **kwargs: Any) -> MagicMock:
        body = kwargs.get("data") or kwargs.get("json") or ""
        if isinstance(body, bytes):
            body = body.decode("utf-8", errors="replace")
        captured_payloads.append(str(body))
        resp = MagicMock()
        resp.status_code = 200
        resp.text = "{}"
        resp.json.return_value = {}
        resp.raise_for_status.return_value = None
        return resp

    mock_session = MagicMock()
    mock_session.request.side_effect = _fake_request

    dev_settings = Settings(
        app_env="dev",
        langsmith_tracing=True,
        langsmith_api_key="ls-test-key",
        langsmith_agent_id="medibridge-discovery",
        langsmith_agent_environment="development",
    )
    anonymizer = build_langsmith_anonymizer(
        pii_redactor=redact_pii,
        payload_sanitizer=sanitize_telemetry_payload,
    )
    ls_client = langsmith.Client(
        api_url=dev_settings.langsmith_endpoint,
        api_key="ls-test-key",
        session=mock_session,
        auto_batch_tracing=False,
        anonymizer=anonymizer,
    )

    @langsmith.traceable(name="discovery_turn_test")
    def _traced_op(user_message: str, summary: str) -> dict[str, str]:
        return {"assistant_text": f"Processed for {summary}"}

    thread_id = str(generate_uuid7())
    with trace_discovery_turn(
        settings=dev_settings,
        thread_id=thread_id,
        user_mode="patient",
        ruleset_version="0.1.0-dev",
        safety_outcome="routine",
        model_profile="fake-deterministic",
        client=ls_client,
    ):
        _traced_op(
            user_message="Raw chest symptom",
            summary="Patient Name: Kamal Perera, NIC 921234567V, phone +94 77 123 4567",
        )

    assert len(captured_payloads) >= 1
    combined = "\n".join(captured_payloads)
    assert thread_id in combined
    assert "Raw chest symptom" not in combined
    assert "Kamal Perera" not in combined
    assert "921234567V" not in combined
    assert "77 123 4567" not in combined
    assert "[REDACTED_NIC]" in combined

    # In production, guest tracing MUST emit zero runs
    prod_session = MagicMock()
    prod_session.request.side_effect = _fake_request
    prod_settings = Settings(
        app_env="production",
        langsmith_tracing=True,
        langsmith_api_key="ls-test-key",
    )
    prod_client = langsmith.Client(
        api_url=prod_settings.langsmith_endpoint,
        api_key="ls-test-key",
        session=prod_session,
        auto_batch_tracing=False,
        anonymizer=anonymizer,
    )
    with trace_discovery_turn(
        settings=prod_settings,
        thread_id=str(generate_uuid7()),
        user_mode="guest",
        ruleset_version="0.1.0-dev",
        safety_outcome="routine",
        model_profile="fake-deterministic",
        client=prod_client,
    ):
        _traced_op(user_message="Guest msg", summary="Guest summary")

    assert prod_session.request.call_count == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_discovery_provider_simulates_outage_only_in_test_env() -> None:
    from starlette.requests import Request

    from app.modules.discovery.domain.errors import ModelProviderError
    from app.modules.discovery.presentation.routes import get_discovery_model_provider

    def _make_request(headers: list[tuple[bytes, bytes]]) -> Request:
        return Request({"type": "http", "headers": headers})

    test_settings = Settings(app_env="test")
    prod_settings = Settings(app_env="production", openai_api_key="sk-test")

    failing_provider = get_discovery_model_provider(
        _make_request([(b"x-test-simulate-provider-failure", b"1")]),
        test_settings,
    )
    assert isinstance(failing_provider, FakeModelProvider)
    with pytest.raises(ModelProviderError):
        await failing_provider.extract_intake(
            isolated_patient_xml="<patient_message>skin rash</patient_message>",
            previous_intake=None,
            clarification_turns_used=0,
            max_tokens=200,
        )

    # Ignored outside APP_ENV=test
    prod_provider = get_discovery_model_provider(
        _make_request([(b"x-test-simulate-provider-failure", b"1")]),
        prod_settings,
    )
    assert isinstance(prod_provider, OpenAIModelProvider)

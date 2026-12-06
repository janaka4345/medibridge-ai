"""Phase-1 LangSmith agent-based tracing seam with centralized PII redaction (ADR-0005)."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Literal

import langsmith
from langsmith.address import AgentAddress, agent_address

from app.modules.discovery.domain.models import UserModeStr
from app.shared.config import Settings

PayloadSanitizer = Callable[[Mapping[str, Any]], dict[str, Any]]
PiiRedactor = Callable[[str], str]

_ENV_TO_AGENT_ENV: dict[str, Literal["local", "development", "staging", "production"]] = {
    "local": "local",
    "development": "development",
    "dev": "development",
    "staging": "staging",
    "production": "production",
    "prod": "production",
}

_GUEST_TRACING_ALLOWED_ENVS: frozenset[str] = frozenset({"local", "dev"})


def should_enable_tracing(settings: Settings, *, user_mode: UserModeStr) -> bool:
    """Return whether LangSmith tracing should be active for this turn.

    - Disabled globally unless `LANGSMITH_TRACING=true`.
    - Guest Session tracing is strictly disabled outside `local` and `dev`.
    """
    if not settings.langsmith_tracing:
        return False
    return not (user_mode == "guest" and settings.app_env not in _GUEST_TRACING_ALLOWED_ENVS)


def build_agent_address(settings: Settings) -> AgentAddress:
    """Construct validated LangSmith agent-based address (never legacy LANGSMITH_PROJECT)."""
    env = _ENV_TO_AGENT_ENV.get(settings.langsmith_agent_environment, "local")
    return agent_address(id=settings.langsmith_agent_id, environment=env)


def build_langsmith_anonymizer(
    *,
    pii_redactor: PiiRedactor,
    payload_sanitizer: PayloadSanitizer,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Wrap safety's centralized PII redactor into a LangSmith Client anonymizer."""

    def _anonymize(data: dict[str, Any]) -> dict[str, Any]:
        sanitized = payload_sanitizer(data)
        return _deep_redact(sanitized, pii_redactor)

    return _anonymize


def _deep_redact(value: Any, pii_redactor: PiiRedactor) -> Any:
    if isinstance(value, str):
        return pii_redactor(value)
    if isinstance(value, Mapping):
        return {k: _deep_redact(v, pii_redactor) for k, v in value.items()}
    if isinstance(value, list):
        return [_deep_redact(item, pii_redactor) for item in value]
    if isinstance(value, tuple):
        return tuple(_deep_redact(item, pii_redactor) for item in value)
    return value


def build_trace_metadata(
    *,
    thread_id: str,
    app_version: str,
    ruleset_version: str | None,
    safety_outcome: str | None,
    user_mode: UserModeStr,
    model_profile: str,
) -> dict[str, Any]:
    """Build stable non-PII LangSmith metadata attached to root and child runs."""
    return {
        "thread_id": thread_id,
        "app_version": app_version,
        "ruleset_version": ruleset_version or "unknown",
        "safety_outcome": safety_outcome or "pending",
        "user_mode": user_mode,
        "model_profile": model_profile,
    }


def build_langsmith_client(
    settings: Settings,
    *,
    pii_redactor: PiiRedactor,
    payload_sanitizer: PayloadSanitizer,
) -> langsmith.Client:
    """Construct a LangSmith Client with centralized PII redaction before export."""
    anonymizer = build_langsmith_anonymizer(
        pii_redactor=pii_redactor,
        payload_sanitizer=payload_sanitizer,
    )
    return langsmith.Client(
        api_url=settings.langsmith_endpoint,
        api_key=settings.langsmith_api_key or None,
        workspace_id=settings.langsmith_workspace_id or None,
        anonymizer=anonymizer,
        tracing_sampling_rate=settings.langsmith_tracing_sampling_rate,
    )


@contextmanager
def discovery_tracing_context(
    *,
    settings: Settings,
    thread_id: str,
    user_mode: UserModeStr,
    ruleset_version: str | None,
    safety_outcome: str | None,
    model_profile: str,
    pii_redactor: PiiRedactor,
    payload_sanitizer: PayloadSanitizer,
    client: langsmith.Client | None = None,
) -> Iterator[dict[str, Any]]:
    """Enter LangSmith agent-based tracing context with PII redaction and guest gating."""
    enabled = should_enable_tracing(settings, user_mode=user_mode)
    metadata = build_trace_metadata(
        thread_id=thread_id,
        app_version=settings.app_version,
        ruleset_version=ruleset_version,
        safety_outcome=safety_outcome,
        user_mode=user_mode,
        model_profile=model_profile,
    )
    if not enabled:
        with langsmith.tracing_context(enabled=False):
            yield metadata
        return

    ls_client = client or build_langsmith_client(
        settings,
        pii_redactor=pii_redactor,
        payload_sanitizer=payload_sanitizer,
    )
    address = build_agent_address(settings)
    with langsmith.tracing_context(
        address=address,
        metadata=metadata,
        tags=[f"env:{settings.app_env}", f"mode:{user_mode}"],
        enabled=True,
        client=ls_client,
        inherit_parent_tags_and_metadata=True,
    ):
        yield metadata

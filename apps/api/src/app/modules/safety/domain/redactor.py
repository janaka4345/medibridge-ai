"""Centralized PII redactor and telemetry/log sanitizer for Sri Lanka context."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

# Emails
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Sri Lankan NIC: old format (9 digits + V/X) and new format (12 digits starting with 19/20)
_SL_NIC_RE = re.compile(r"\b(?:\d{9}[vVxX]|(?:19|20)\d{10})\b")

# Sri Lankan phone numbers: +94 / 0094 / 94 followed by 9 digits, or local 0XX followed by 7 digits
# Preserves emergency shortcodes like 1990 and 1926.
_SL_PHONE_RE = re.compile(
    r"(?<!\w)(?:(?:\+|00)?94[\s.-]?(?:0)?[1-9]\d[\s.-]?\d{3}[\s.-]?\d{4}|0[1-9]\d[\s.-]?\d{3}[\s.-]?\d{4})(?!\w)"
)

# Sri Lankan street addresses (e.g., "No. 42, Galle Road, Colombo 03" or "Address: ...")
_SL_ADDRESS_RE = re.compile(
    r"(?:"
    r"\b(?:No\.?\s*\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?|\d+[A-Za-z]?/\d+[A-Za-z]?)\s*,?\s*"
    r"[A-Za-z][A-Za-z\s.'-]{1,40}\b(?:Road|Rd|Street|St|Lane|Ln|Mawatha|Avenue|Ave|Place|Gardens)\b"
    r"(?:,\s*[A-Za-z][A-Za-z\s0-9-]{1,30})?"
    r"|\b(?i:address)\s*[:=-]\s*[^\n;]{5,80}"
    r")"
)

# Explicit name patterns in free text / structured logs (case-insensitive label, capitalized name)
_EXPLICIT_NAME_RE = re.compile(
    r"(\b(?:(?i:patient\s+name|full\s+name|name|patient)\s*[:=-]\s*|(?i:my\s+name\s+is)\s+))"
    r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"
)

# Embedded XML-isolated raw patient messages (must never leave process in logs or traces)
_PATIENT_MESSAGE_TAG_RE = re.compile(
    r"<patient_message>.*?</patient_message>",
    re.DOTALL | re.IGNORECASE,
)

# Keys whose values contain raw symptom / patient free text and must be excluded from logs
RAW_HEALTH_TEXT_KEYS: frozenset[str] = frozenset(
    {
        "message",
        "raw_message",
        "patient_message",
        "symptom_text",
        "symptoms_raw",
        "free_text",
        "user_message",
    }
)


def redact_pii(text: str) -> str:
    """Strip embedded patient messages, SL phone numbers, NICs, emails, addresses, and names."""
    redacted = _PATIENT_MESSAGE_TAG_RE.sub(
        "<patient_message>[REDACTED_PATIENT_MESSAGE]</patient_message>", text
    )
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", redacted)
    redacted = _SL_NIC_RE.sub("[REDACTED_NIC]", redacted)
    redacted = _SL_PHONE_RE.sub("[REDACTED_PHONE]", redacted)
    redacted = _SL_ADDRESS_RE.sub("[REDACTED_ADDRESS]", redacted)
    redacted = _EXPLICIT_NAME_RE.sub(r"\1[REDACTED_NAME]", redacted)
    return redacted


def sanitize_telemetry_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Return a log/trace-safe copy with PII redacted and raw symptom text excluded."""
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        if key.lower() in RAW_HEALTH_TEXT_KEYS:
            continue
        sanitized[key] = _sanitize_value(value)
    return sanitized


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, str):
        return redact_pii(value)
    if isinstance(value, Mapping):
        return sanitize_telemetry_payload(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_sanitize_value(item) for item in value)
    return value

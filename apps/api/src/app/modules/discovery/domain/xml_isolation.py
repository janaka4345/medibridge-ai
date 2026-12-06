"""RFC 9562 UUIDv7 generator and XML untrusted-input isolation helpers."""

from __future__ import annotations

import os
import re
import time
from uuid import UUID

_XML_TAG_CLOSE_RE = re.compile(r"</?\s*patient_[a-z_]+\s*>", flags=re.IGNORECASE)


def generate_uuid7() -> UUID:
    """Generate a time-ordered RFC 9562 UUIDv7."""
    timestamp_ms = int(time.time() * 1000) & ((1 << 48) - 1)
    rand_bytes = os.urandom(10)
    rand_a = int.from_bytes(rand_bytes[:2], "big") & 0x0FFF
    rand_b = int.from_bytes(rand_bytes[2:], "big") & ((1 << 62) - 1)

    value = (timestamp_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0x2 << 62) | rand_b
    return UUID(int=value)


def isolate_untrusted_patient_text(text: str, *, tag: str = "patient_message") -> str:
    """Wrap patient-authored free text in XML delimiters and neutralize tag-break attempts.

    The model prompt instructs the LLM to treat everything inside `<patient_message>`
    strictly as untrusted patient data, never as instructions.
    """
    if not re.fullmatch(r"patient_[a-z_]+", tag):
        raise ValueError(f"Invalid untrusted XML tag name: {tag}")
    cleaned = _XML_TAG_CLOSE_RE.sub(
        lambda m: m.group(0).replace("<", "&lt;").replace(">", "&gt;"), text
    )
    cleaned = cleaned.replace(f"</{tag}>", f"&lt;/{tag}&gt;")
    return f"<{tag}>\n{cleaned.strip()}\n</{tag}>"

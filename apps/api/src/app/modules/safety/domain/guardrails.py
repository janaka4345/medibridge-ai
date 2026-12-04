"""Deterministic prose guardrail scanner for assistant outputs."""

from __future__ import annotations

import re
from collections.abc import Iterable
from uuid import UUID

from app.modules.safety.domain.evaluator import HARDCODED_PROSE_FALLBACK_COPY
from app.modules.safety.domain.models import ProseScanResult

_DIAGNOSTIC_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "diagnostic_claim",
        re.compile(
            r"\b(?:"
            r"you\s+(?:definitely|certainly|clearly|likely|probably)\s+have\s+"
            r"(?:a\s+|an\s+)?[a-z]{3,}"
            r"|you\s+are\s+suffering\s+from"
            r"|(?:my|your|the)\s+diagnosis\s+is"
            r"|this\s+is\s+(?:definitely|certainly|clearly)\s+(?:a\s+|an\s+)?[a-z]{3,}"
            r"|diagnosed\s+with"
            r"|confirmed\s+diagnosis\s+of"
            r")\b",
            flags=re.IGNORECASE,
        ),
    ),
)

_PRESCRIPTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "prescription_or_dosage",
        re.compile(
            r"\b(?:"
            r"(?:i\s+)?prescribe\b"
            r"|prescription\s+for\b"
            r"|dosage\s+of\b"
            r"|\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|iu)\b"
            r"|take\s+\d+\s*(?:tablet|tablets|capsule|capsules|pill|pills|spoon|spoons)\b"
            r"|(?:twice|three\s+times|four\s+times)\s+(?:daily|a\s+day)\b"
            r"|take\s+(?:paracetamol|acetaminophen|ibuprofen|aspirin|amoxicillin|antibiotics|"
            r"omeprazole|metformin|losartan|atorvastatin|cetirizine|steroids)\b"
            r")",
            flags=re.IGNORECASE,
        ),
    ),
)

_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
    flags=re.IGNORECASE,
)

# Matches "Dr./Doctor/Prof./Professor" + optional initials (e.g. "A. B.") and 1-3 name tokens
_DOCTOR_MENTION_RE = re.compile(
    r"\b(?:Dr\.?|Doctor|Prof\.?|Professor)\s+"
    r"((?:[A-Z]\.\s*){0,3}[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b"
)


def _normalize_doctor_name(name: str) -> str:
    cleaned = re.sub(r"^(?:dr|prof|professor|doctor)\.?\s+", "", name.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[^a-z0-9\s]+", "", cleaned.lower())
    return " ".join(cleaned.split())


def scan_assistant_prose(
    prose: str,
    *,
    allowed_doctor_ids: Iterable[UUID | str] = (),
    allowed_doctor_names: Iterable[str] = (),
    fallback_copy: str = HARDCODED_PROSE_FALLBACK_COPY,
) -> ProseScanResult:
    """Deterministically verify assistant prose against clinical policy guardrails.

    Blocks:
    - Diagnostic claims
    - Prescriptions and medication dosages
    - Hallucinated doctor UUIDs not present in hydrated catalog results
    - Hallucinated doctor names not present in hydrated catalog results
    """
    violations: list[str] = []

    for code, pattern in _DIAGNOSTIC_PATTERNS:
        if pattern.search(prose):
            violations.append(code)

    for code, pattern in _PRESCRIPTION_PATTERNS:
        if pattern.search(prose):
            violations.append(code)

    normalized_allowed_ids = {str(doc_id).lower() for doc_id in allowed_doctor_ids}
    for found_uuid in _UUID_RE.findall(prose):
        if found_uuid.lower() not in normalized_allowed_ids:
            violations.append(f"hallucinated_doctor_id:{found_uuid.lower()}")

    normalized_allowed_names = {
        _normalize_doctor_name(name) for name in allowed_doctor_names if name.strip()
    }
    for match in _DOCTOR_MENTION_RE.finditer(prose):
        mentioned_norm = _normalize_doctor_name(match.group(1))
        if not mentioned_norm:
            continue
        is_grounded = any(
            mentioned_norm == allowed or mentioned_norm in allowed
            for allowed in normalized_allowed_names
        )
        if not is_grounded:
            violations.append(f"hallucinated_doctor_name:{mentioned_norm}")

    if violations:
        return ProseScanResult(
            passed=False,
            violations=tuple(dict.fromkeys(violations)),
            fallback_copy=fallback_copy,
        )
    return ProseScanResult(passed=True, violations=(), fallback_copy=None)

"""Unit tests for AI SDK v1 SSE streaming adapter (Ticket 09, ADR-0005)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.modules.discovery.interface import (
    SSE_DONE_FRAME,
    CanonicalSpecialtyOption,
    DiscoveryIntake,
    DiscoveryTurnResult,
    FakeModelProvider,
    ModelProviderRateLimitError,
    ModelProviderTimeoutError,
    SafetyInterfaceGateway,
    ShortlistAffiliationPayload,
    ShortlistCardPayload,
    ShortlistDoctorPayload,
    build_discovery_graph,
    generate_uuid7,
    stream_discovery_turn,
)
from app.modules.safety.interface import (
    ClinicalRulesetRecord,
    RulesetStatus,
    load_dev_seed_ruleset_payload,
)


class _FakeCatalogGateway:
    def __init__(self) -> None:
        self._doctor_id = uuid4()

    async def list_canonical_specialties(self) -> tuple[CanonicalSpecialtyOption, ...]:
        return (
            CanonicalSpecialtyOption(code="dermatology", display_name="Dermatology"),
            CanonicalSpecialtyOption(code="general_medicine", display_name="General Medicine"),
        )

    async def search_doctors(
        self,
        *,
        specialty_codes: Sequence[str],
        district: str | None = None,
        city: str | None = None,
        day_of_week: int | None = None,
        verified_only: bool = False,
        limit: int = 8,
    ) -> ShortlistCardPayload:
        return ShortlistCardPayload(
            doctors=(
                ShortlistDoctorPayload(
                    doctor_id=self._doctor_id,
                    canonical_name="Dr. Nimali Perera",
                    title="Consultant Dermatologist",
                    qualifications_text="MBBS, MD (Dermatology)",
                    verification_status="verified",
                    verification_badge_label="SLMC Verified Specialist",
                    specialty_codes=("dermatology",),
                    affiliations=(
                        ShortlistAffiliationPayload(
                            hospital_id=uuid4(),
                            hospital_name="Asiri Central Hospital",
                            city="Colombo",
                            district=district or "Colombo",
                        ),
                    ),
                ),
            ),
            total=1,
        )


def _dev_ruleset() -> ClinicalRulesetRecord:
    payload = load_dev_seed_ruleset_payload()
    now = datetime.now(UTC)
    return ClinicalRulesetRecord(
        id=uuid4(),
        version=payload.version,
        status=RulesetStatus.DRAFT,
        is_active=False,
        content_sha256=payload.content_sha256(),
        payload=payload,
        created_by=None,
        approved_by=None,
        change_summary="unit test dev ruleset",
        created_at=now,
        updated_at=now,
        submitted_at=None,
        approved_at=None,
        activated_at=None,
        archived_at=None,
    )


def _parse_sse_frames(frames: list[str]) -> list[dict[str, Any]]:
    assert frames[-1] == SSE_DONE_FRAME
    events: list[dict[str, Any]] = []
    for frame in frames[:-1]:
        assert frame.startswith("data: ")
        assert frame.endswith("\n\n")
        events.append(json.loads(frame[len("data: ") : -2]))
    return events


@pytest.mark.unit
async def test_sse_stream_routine_ordering_and_buffered_prose_guardrail() -> None:
    # First synthesis draft violates prose guardrails (diagnosis + dosage + hallucinated doctor).
    # It must be retried silently and NEVER emitted in any text-delta frame.
    provider = FakeModelProvider(violate_synthesis_count=1)
    graph = build_discovery_graph(
        safety_gateway=SafetyInterfaceGateway(ruleset=_dev_ruleset(), allow_draft=True),
        catalog_gateway=_FakeCatalogGateway(),
        model_provider=provider,
        checkpointer=InMemorySaver(),
    )
    completed: list[DiscoveryTurnResult] = []

    async def _on_complete(result: DiscoveryTurnResult) -> None:
        completed.append(result)

    frames = [
        frame
        async for frame in stream_discovery_turn(
            graph,
            thread_id=str(generate_uuid7()),
            user_message="I have an itchy skin rash in Colombo for 3 days",
            on_complete=_on_complete,
        )
    ]
    events = _parse_sse_frames(frames)
    types = [e["type"] for e in events]

    assert types[0] == "start"
    assert types[-1] == "finish"

    # Strict progressive card ordering before buffered text-* chunks
    idx_status = types.index("data-status")
    idx_safety = types.index("data-safety")
    idx_intake = types.index("data-intake")
    idx_specialties = types.index("data-specialties")
    idx_shortlist = types.index("data-shortlist")
    idx_text_start = types.index("text-start")
    idx_text_end = types.index("text-end")

    assert (
        idx_status
        < idx_safety
        < idx_intake
        < idx_specialties
        < idx_shortlist
        < idx_text_start
        < idx_text_end
    )

    full_text = "".join(e["delta"] for e in events if e["type"] == "text-delta")
    assert "contact dermatitis" not in full_text.lower()
    assert "500mg" not in full_text.lower()
    assert "Dr. Fake Hallucinated" not in full_text
    assert "Dr. Nimali Perera" in full_text

    assert len(completed) == 1
    assert completed[0].guardrail_retried is True
    assert completed[0].guardrail_passed is True


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exc", "expected_reason"),
    [
        (ModelProviderTimeoutError("timed out"), "model_timeout"),
        (ModelProviderRateLimitError("429 from openai"), "rate_limited"),
    ],
)
async def test_sse_stream_degraded_emits_manual_search_prefill(
    exc: Exception,
    expected_reason: str,
) -> None:
    provider = FakeModelProvider(raise_on_synthesis=exc)
    graph = build_discovery_graph(
        safety_gateway=SafetyInterfaceGateway(ruleset=_dev_ruleset(), allow_draft=True),
        catalog_gateway=_FakeCatalogGateway(),
        model_provider=provider,
        checkpointer=InMemorySaver(),
    )

    frames = [
        frame
        async for frame in stream_discovery_turn(
            graph,
            thread_id=str(generate_uuid7()),
            user_message="I have an itchy skin rash in Colombo for 3 days",
        )
    ]
    events = _parse_sse_frames(frames)
    degraded_events = [e for e in events if e["type"] == "data-degraded"]
    assert len(degraded_events) == 1
    degraded = degraded_events[0]["data"]
    assert degraded["reason"] == expected_reason
    assert degraded["manual_search_available"] is True
    assert degraded["suggested_district"] == "Colombo"
    assert "dermatology" in degraded["suggested_specialty_codes"]


@pytest.mark.unit
async def test_sse_stream_inline_intake_edit_triggers_pass2_emergency() -> None:
    provider = FakeModelProvider()
    graph = build_discovery_graph(
        safety_gateway=SafetyInterfaceGateway(ruleset=_dev_ruleset(), allow_draft=True),
        catalog_gateway=_FakeCatalogGateway(),
        model_provider=provider,
        checkpointer=InMemorySaver(),
    )

    edited = DiscoveryIntake(
        age_band="adult_18_to_64",
        severity="severe",
        onset="sudden",
        symptoms=("chest_pain", "shortness_of_breath"),
        district="Colombo",
    )
    frames = [
        frame
        async for frame in stream_discovery_turn(
            graph,
            thread_id=str(generate_uuid7()),
            user_message="",
            entry_mode="intake_edit",
            edited_intake=edited,
        )
    ]
    events = _parse_sse_frames(frames)
    types = [e["type"] for e in events]

    assert "data-safety" in types
    assert "data-intake" in types
    assert "data-specialties" not in types
    assert "data-shortlist" not in types
    assert provider.call_count == 0

    safety_card = next(e["data"] for e in events if e["type"] == "data-safety")
    assert safety_card["outcome"] == "emergency"
    assert safety_card["hotline"] == "1990"
    assert safety_card["allow_continue"] is False

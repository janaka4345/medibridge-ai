"""Vercel AI SDK v1 UI Message Stream (SSE) adapter for LangGraph Doctor Discovery (ADR-0005).

Emits progressive custom `data-*` parts per graph node (`data-status`, `data-safety`,
`data-intake`, `data-specialties`, `data-shortlist`, `data-degraded`) while buffering
assistant prose until the deterministic `prose_guardrail` (or terminal safety/degraded
node) approves it, then streaming `text-start` / `text-delta` / `text-end`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.modules.discovery.application.graph import build_turn_input
from app.modules.discovery.domain.models import (
    DegradedCardPayload,
    DiscoveryIntake,
    DiscoveryTurnResult,
    EntryModeStr,
    IntakeCardPayload,
    SafetyCardPayload,
    ShortlistCardPayload,
    SpecialtiesCardPayload,
)
from app.modules.discovery.domain.xml_isolation import generate_uuid7

logger = logging.getLogger(__name__)

AI_SDK_UI_STREAM_HEADERS: dict[str, str] = {
    "Cache-Control": "no-cache, no-transform",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
    "x-vercel-ai-ui-message-stream": "v1",
}

SSE_DONE_FRAME = "data: [DONE]\n\n"

_UNEXPECTED_DEGRADED_MESSAGE = (
    "Our conversational assistant is temporarily unavailable. You can still search our "
    "verified doctor directory directly using manual search."
)


def format_sse_event(payload: dict[str, Any]) -> str:
    """Serialize a single AI SDK v1 UI Message Stream JSON chunk as an SSE data frame."""
    return f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"


def _status_event(stage: str, label: str) -> str:
    return format_sse_event(
        {
            "type": "data-status",
            "data": {"stage": stage, "label": label},
            "transient": True,
        }
    )


def _chunk_text(text: str, chunk_size: int) -> list[str]:
    if not text:
        return []
    if chunk_size <= 0 or len(text) <= chunk_size:
        return [text]
    chunks: list[str] = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            split_at = text.rfind(" ", start, end)
            if split_at > start:
                end = split_at + 1
        chunks.append(text[start:end])
        start = end
    return chunks


def _build_turn_result(thread_id: str, state: dict[str, Any]) -> DiscoveryTurnResult:
    safety_raw = state.get("safety")
    safety = (
        SafetyCardPayload.model_validate(safety_raw)
        if safety_raw is not None
        else SafetyCardPayload(outcome="routine")
    )
    intake_raw = state.get("intake")
    intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
    specialties_raw = state.get("specialties")
    specialties = (
        SpecialtiesCardPayload.model_validate(specialties_raw)
        if specialties_raw is not None
        else None
    )
    shortlist_raw = state.get("shortlist")
    shortlist = (
        ShortlistCardPayload.model_validate(shortlist_raw) if shortlist_raw is not None else None
    )
    degraded_raw = state.get("degraded")
    degraded = (
        DegradedCardPayload.model_validate(degraded_raw) if degraded_raw is not None else None
    )

    return DiscoveryTurnResult(
        thread_id=thread_id,
        safety=safety,
        intake=intake,
        specialties=specialties,
        shortlist=shortlist,
        degraded=degraded,
        assistant_text=str(state.get("assistant_text") or ""),
        trajectory_nodes=tuple(state.get("trajectory_nodes") or ()),
        clarification_turns_used=int(state.get("clarification_turns_used", 0)),
        awaiting_clarification=bool(state.get("awaiting_clarification", False)),
        llm_calls_used=int(state.get("llm_calls_used", 0)),
        guardrail_passed=bool(state.get("guardrail_passed", False)),
        guardrail_retried=bool(state.get("guardrail_retried", False)),
        guardrail_violations=tuple(state.get("guardrail_violations") or ()),
        ruleset_version=state.get("ruleset_version"),
        degraded_reason=state.get("degraded_reason"),
    )


async def stream_discovery_turn(
    compiled_graph: Any,
    *,
    thread_id: str,
    user_message: str,
    entry_mode: EntryModeStr = "message",
    edited_intake: DiscoveryIntake | None = None,
    run_metadata: dict[str, Any] | None = None,
    on_complete: Callable[[DiscoveryTurnResult], Awaitable[None]] | None = None,
    text_chunk_size: int = 80,
) -> AsyncIterator[str]:
    """Run one LangGraph turn and yield AI SDK v1 SSE frames progressively."""
    message_id = str(generate_uuid7())
    text_part_id = f"text-{message_id}"
    safety_part_id = f"safety-{message_id}"
    intake_part_id = f"intake-{message_id}"
    specialties_part_id = f"specialties-{message_id}"
    shortlist_part_id = f"shortlist-{message_id}"
    degraded_part_id = f"degraded-{message_id}"

    yield format_sse_event({"type": "start", "messageId": message_id})
    yield _status_event(
        "checking_safety",
        (
            "Re-checking safety for your updated health summary"
            if entry_mode == "intake_edit"
            else "Checking for urgent safety signs"
        ),
    )

    turn_input = build_turn_input(
        user_message=user_message,
        entry_mode=entry_mode,
        edited_intake=edited_intake,
    )
    config: dict[str, Any] = {
        "configurable": {"thread_id": thread_id},
        "metadata": {"thread_id": thread_id, **(run_metadata or {})},
    }

    accumulated: dict[str, Any] = dict(turn_input)
    last_emitted_safety_json: str | None = None
    degraded_emitted = False

    try:
        async for chunk in compiled_graph.astream(
            turn_input,
            config=config,
            stream_mode="updates",
        ):
            if not isinstance(chunk, dict):
                continue

            for node_name, update in chunk.items():
                if not isinstance(update, dict):
                    continue
                accumulated.update(update)

                if node_name == "pass1_safety_gate":
                    safety_raw = update.get("safety")
                    if safety_raw is not None:
                        safety = SafetyCardPayload.model_validate(safety_raw)
                        last_emitted_safety_json = safety.model_dump_json()
                        yield format_sse_event(
                            {
                                "type": "data-safety",
                                "id": safety_part_id,
                                "data": safety.model_dump(mode="json"),
                            }
                        )
                        if safety.outcome != "emergency":
                            yield _status_event(
                                "extracting_intake",
                                "Organizing your health details",
                            )

                elif node_name == "intake_extract":
                    degraded_raw = update.get("degraded")
                    if degraded_raw is not None:
                        degraded = DegradedCardPayload.model_validate(degraded_raw)
                        degraded_emitted = True
                        yield format_sse_event(
                            {
                                "type": "data-degraded",
                                "id": degraded_part_id,
                                "data": degraded.model_dump(mode="json"),
                            }
                        )
                    elif update.get("intake") is not None:
                        intake = DiscoveryIntake.model_validate(update["intake"])
                        intake_card = IntakeCardPayload(
                            intake=intake,
                            editable=True,
                            clarification_turns_used=int(
                                accumulated.get("clarification_turns_used", 0)
                            ),
                        )
                        yield format_sse_event(
                            {
                                "type": "data-intake",
                                "id": intake_part_id,
                                "data": intake_card.model_dump(mode="json"),
                            }
                        )

                elif node_name == "pass2_safety_gate":
                    safety_raw = update.get("safety")
                    if safety_raw is not None:
                        safety = SafetyCardPayload.model_validate(safety_raw)
                        safety_json = safety.model_dump_json()
                        if entry_mode == "intake_edit" or safety_json != last_emitted_safety_json:
                            last_emitted_safety_json = safety_json
                            yield format_sse_event(
                                {
                                    "type": "data-safety",
                                    "id": safety_part_id,
                                    "data": safety.model_dump(mode="json"),
                                }
                            )
                        if entry_mode == "intake_edit" and update.get("intake") is not None:
                            intake = DiscoveryIntake.model_validate(update["intake"])
                            intake_card = IntakeCardPayload(
                                intake=intake,
                                editable=True,
                                clarification_turns_used=int(
                                    accumulated.get("clarification_turns_used", 0)
                                ),
                            )
                            yield format_sse_event(
                                {
                                    "type": "data-intake",
                                    "id": intake_part_id,
                                    "data": intake_card.model_dump(mode="json"),
                                }
                            )
                        if safety.outcome != "emergency":
                            needs_clar = bool(accumulated.get("needs_clarification", False))
                            if entry_mode == "intake_edit" or not needs_clar:
                                yield _status_event(
                                    "navigating_specialties",
                                    "Matching relevant medical specialties",
                                )

                elif node_name == "specialty_navigation":
                    specialties_raw = update.get("specialties")
                    if specialties_raw is not None:
                        specialties = SpecialtiesCardPayload.model_validate(specialties_raw)
                        yield format_sse_event(
                            {
                                "type": "data-specialties",
                                "id": specialties_part_id,
                                "data": specialties.model_dump(mode="json"),
                            }
                        )
                        yield _status_event(
                            "searching_doctors",
                            "Finding doctors and published schedules",
                        )

                elif node_name == "catalog_search":
                    shortlist_raw = update.get("shortlist")
                    if shortlist_raw is not None:
                        shortlist = ShortlistCardPayload.model_validate(shortlist_raw)
                        yield format_sse_event(
                            {
                                "type": "data-shortlist",
                                "id": shortlist_part_id,
                                "data": shortlist.model_dump(mode="json"),
                            }
                        )
                        yield _status_event(
                            "drafting_response",
                            "Preparing a clear summary",
                        )

                elif node_name == "response_synthesis":
                    degraded_raw = update.get("degraded")
                    if degraded_raw is not None and not degraded_emitted:
                        degraded = DegradedCardPayload.model_validate(degraded_raw)
                        degraded_emitted = True
                        yield format_sse_event(
                            {
                                "type": "data-degraded",
                                "id": degraded_part_id,
                                "data": degraded.model_dump(mode="json"),
                            }
                        )

        result = _build_turn_result(thread_id, accumulated)
        if on_complete is not None:
            await on_complete(result)

        if result.assistant_text:
            yield format_sse_event({"type": "text-start", "id": text_part_id})
            for delta in _chunk_text(result.assistant_text, text_chunk_size):
                yield format_sse_event({"type": "text-delta", "id": text_part_id, "delta": delta})
            yield format_sse_event({"type": "text-end", "id": text_part_id})

    except Exception:
        logger.exception("Unexpected error during discovery SSE stream for thread %s", thread_id)
        if not degraded_emitted:
            fallback = DegradedCardPayload(
                reason="internal_error",
                message=_UNEXPECTED_DEGRADED_MESSAGE,
                manual_search_available=True,
            )
            yield format_sse_event(
                {
                    "type": "data-degraded",
                    "id": degraded_part_id,
                    "data": fallback.model_dump(mode="json"),
                }
            )
        yield format_sse_event({"type": "text-start", "id": text_part_id})
        yield format_sse_event(
            {
                "type": "text-delta",
                "id": text_part_id,
                "delta": _UNEXPECTED_DEGRADED_MESSAGE,
            }
        )
        yield format_sse_event({"type": "text-end", "id": text_part_id})

    yield format_sse_event({"type": "finish", "finishReason": "stop"})
    yield SSE_DONE_FRAME

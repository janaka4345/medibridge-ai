"""Explicit deterministic LangGraph StateGraph for Doctor Discovery (ADR-0005)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any, TypedDict, TypeVar, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from app.modules.discovery.application.ports import (
    CanonicalSpecialtyOption,
    CatalogGateway,
    ModelProvider,
    SafetyGateway,
)
from app.modules.discovery.domain.errors import (
    ModelProviderError,
    ModelProviderTimeoutError,
    TurnBudgetExceededError,
)
from app.modules.discovery.domain.models import (
    DegradedCardPayload,
    DiscoveryIntake,
    DiscoveryTurnResult,
    EntryModeStr,
    SafetyCardPayload,
    ShortlistCardPayload,
    SpecialtiesCardPayload,
    SpecialtyItemPayload,
    TurnBounds,
    merge_intake,
)
from app.modules.discovery.domain.xml_isolation import isolate_untrusted_patient_text

T = TypeVar("T")

_OUTCOME_RANK: dict[str, int] = {
    "routine": 0,
    "urgent_same_day": 1,
    "emergency": 2,
}

_DEFAULT_CLARIFICATION_PROMPT = (
    "Could you share a bit more about your main symptoms (and optionally how long they have "
    "lasted or your preferred district) so I can suggest the most relevant specialties?"
)

_DEFAULT_EMERGENCY_FALLBACK = (
    "If you or someone with you may have a medical emergency, please call 1990 "
    "(Suwa Seriya ambulance service) immediately or go to the nearest Emergency Treatment Unit "
    "(ETU). For emotional distress or self-harm, call 1926 or 1990 right away."
)

_DEFAULT_DEGRADED_MESSAGE = (
    "Our conversational assistant is temporarily unavailable. You can still search our "
    "verified doctor directory directly using manual search."
)


class DiscoveryGraphState(TypedDict, total=False):
    # Per-turn inputs
    user_message: str
    entry_mode: EntryModeStr
    edited_intake: dict[str, Any] | None
    turn_started_at: float

    # Checkpointed multi-turn memory
    intake: dict[str, Any] | None
    clarification_turns_used: int
    awaiting_clarification: bool
    last_safety_outcome: str | None

    # Per-turn outputs & telemetry
    safety: dict[str, Any] | None
    specialties: dict[str, Any] | None
    shortlist: dict[str, Any] | None
    degraded: dict[str, Any] | None
    draft_assistant_text: str
    assistant_text: str
    clarification_question: str | None
    needs_clarification: bool
    trajectory_nodes: list[str]
    llm_calls_used: int
    guardrail_retries_used: int
    guardrail_violations: list[str]
    guardrail_passed: bool
    guardrail_retried: bool
    ruleset_version: str | None
    degraded_reason: str | None


def _combine_safety_cards(
    pass1: SafetyCardPayload | None,
    pass2: SafetyCardPayload,
) -> SafetyCardPayload:
    if pass1 is None:
        return pass2
    if _OUTCOME_RANK[pass1.outcome] > _OUTCOME_RANK[pass2.outcome]:
        merged_rules = tuple(dict.fromkeys((*pass1.matched_rule_ids, *pass2.matched_rule_ids)))
        return pass1.model_copy(update={"matched_rule_ids": merged_rules})
    if _OUTCOME_RANK[pass2.outcome] > _OUTCOME_RANK[pass1.outcome]:
        merged_rules = tuple(dict.fromkeys((*pass2.matched_rule_ids, *pass1.matched_rule_ids)))
        return pass2.model_copy(update={"matched_rule_ids": merged_rules})
    merged_rules = tuple(dict.fromkeys((*pass1.matched_rule_ids, *pass2.matched_rule_ids)))
    winning = pass1 if pass1.escalation_copy and not pass2.escalation_copy else pass2
    return winning.model_copy(update={"matched_rule_ids": merged_rules})


def _remaining_turn_seconds(state: DiscoveryGraphState, bounds: TurnBounds) -> float:
    started_at = state.get("turn_started_at")
    if started_at is None:
        return bounds.turn_timeout_seconds
    return bounds.turn_timeout_seconds - (time.monotonic() - started_at)


async def _call_llm_bounded(
    state: DiscoveryGraphState,
    bounds: TurnBounds,
    *,
    node_timeout_seconds: float,
    max_transient_retries: int,
    fn: Callable[[], Awaitable[T]],
) -> tuple[T, int]:
    """Execute a single LLM call under wall-clock, call-count, and transient retry bounds."""
    calls_used = int(state.get("llm_calls_used", 0))
    last_error: Exception | None = None

    for attempt in range(max_transient_retries + 1):
        remaining = _remaining_turn_seconds(state, bounds)
        if remaining <= 0:
            raise TurnBudgetExceededError("Turn wall-clock timeout exceeded")
        if calls_used >= bounds.max_llm_calls:
            raise TurnBudgetExceededError("Maximum LLM calls per turn exceeded")

        effective_timeout = min(node_timeout_seconds, remaining)
        calls_used += 1
        try:
            result = await asyncio.wait_for(fn(), timeout=effective_timeout)
            return result, calls_used
        except TimeoutError as exc:
            last_error = ModelProviderTimeoutError("LLM call exceeded timeout")
            if attempt >= max_transient_retries:
                raise last_error from exc
        except ModelProviderError as exc:
            last_error = exc
            if not exc.retryable or attempt >= max_transient_retries:
                raise

    assert last_error is not None
    raise last_error


def _build_degraded_update(
    state: DiscoveryGraphState,
    *,
    reason: str,
    trajectory: list[str],
    llm_calls_used: int,
) -> dict[str, Any]:
    intake_raw = state.get("intake")
    district = intake_raw.get("district") if isinstance(intake_raw, dict) else None
    specialties_raw = state.get("specialties")
    suggested_codes: tuple[str, ...] = ()
    if isinstance(specialties_raw, dict) and specialties_raw.get("items"):
        suggested_codes = tuple(
            str(item["specialty_code"])
            for item in specialties_raw["items"]
            if "specialty_code" in item
        )

    degraded = DegradedCardPayload(
        reason=reason,
        message=_DEFAULT_DEGRADED_MESSAGE,
        manual_search_available=True,
        suggested_specialty_codes=suggested_codes,
        suggested_district=district,
    )
    return {
        "degraded": degraded.model_dump(mode="json"),
        "degraded_reason": reason,
        "trajectory_nodes": trajectory,
        "llm_calls_used": llm_calls_used,
    }


def build_discovery_graph(
    *,
    safety_gateway: SafetyGateway,
    catalog_gateway: CatalogGateway,
    model_provider: ModelProvider,
    bounds: TurnBounds | None = None,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> Any:
    """Compile the explicit deterministic LangGraph StateGraph for Doctor Discovery."""
    active_bounds = bounds or TurnBounds()

    def _route_entry(state: DiscoveryGraphState) -> str:
        if state.get("entry_mode") == "intake_edit":
            return "pass2_safety_gate"
        return "pass1_safety_gate"

    async def pass1_safety_gate(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "pass1_safety_gate"]
        message = state.get("user_message", "")
        safety = safety_gateway.evaluate_pass1(message)
        return {
            "safety": safety.model_dump(mode="json"),
            "ruleset_version": safety.ruleset_version,
            "last_safety_outcome": safety.outcome,
            "trajectory_nodes": trajectory,
        }

    def _route_after_pass1(state: DiscoveryGraphState) -> str:
        safety_raw = state.get("safety") or {}
        if safety_raw.get("outcome") == "emergency":
            return "emergency_response"
        return "intake_extract"

    async def intake_extract(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "intake_extract"]
        prior_raw = state.get("intake")
        prior_intake = DiscoveryIntake.model_validate(prior_raw) if prior_raw else None
        isolated_xml = isolate_untrusted_patient_text(
            state.get("user_message", ""), tag="patient_message"
        )
        clarifications_used = int(state.get("clarification_turns_used", 0))

        try:
            extraction, calls_used = await _call_llm_bounded(
                state,
                active_bounds,
                node_timeout_seconds=active_bounds.intake_timeout_seconds,
                max_transient_retries=active_bounds.max_transient_retries,
                fn=lambda: model_provider.extract_intake(
                    isolated_patient_xml=isolated_xml,
                    previous_intake=prior_intake,
                    clarification_turns_used=clarifications_used,
                    max_tokens=active_bounds.intake_max_tokens,
                ),
            )
        except TurnBudgetExceededError:
            return _build_degraded_update(
                state,
                reason="turn_budget_exceeded",
                trajectory=trajectory,
                llm_calls_used=int(state.get("llm_calls_used", 0)),
            )
        except ModelProviderTimeoutError:
            return _build_degraded_update(
                state,
                reason="model_timeout",
                trajectory=trajectory,
                llm_calls_used=min(
                    active_bounds.max_llm_calls,
                    int(state.get("llm_calls_used", 0)) + active_bounds.max_transient_retries + 1,
                ),
            )
        except ModelProviderError:
            return _build_degraded_update(
                state,
                reason="model_unavailable",
                trajectory=trajectory,
                llm_calls_used=min(
                    active_bounds.max_llm_calls,
                    int(state.get("llm_calls_used", 0)) + 1,
                ),
            )

        merged = merge_intake(prior_intake, extraction.intake)
        return {
            "intake": merged.model_dump(mode="json"),
            "needs_clarification": extraction.needs_clarification,
            "clarification_question": extraction.clarification_question,
            "trajectory_nodes": trajectory,
            "llm_calls_used": calls_used,
        }

    def _route_after_intake(state: DiscoveryGraphState) -> str:
        if state.get("degraded") is not None:
            return "degraded_response"
        return "pass2_safety_gate"

    async def pass2_safety_gate(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "pass2_safety_gate"]
        entry_mode = state.get("entry_mode", "message")
        edited_raw = state.get("edited_intake")
        if entry_mode == "intake_edit" and edited_raw is not None:
            intake = DiscoveryIntake.model_validate(edited_raw)
            message = ""
        else:
            intake_raw = state.get("intake")
            intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
            message = state.get("user_message", "")

        pass2 = safety_gateway.evaluate_pass2(intake, message=message)
        pass1_raw = state.get("safety")
        pass1 = SafetyCardPayload.model_validate(pass1_raw) if pass1_raw else None
        combined = _combine_safety_cards(pass1, pass2)

        return {
            "intake": intake.model_dump(mode="json"),
            "safety": combined.model_dump(mode="json"),
            "ruleset_version": combined.ruleset_version or state.get("ruleset_version"),
            "last_safety_outcome": combined.outcome,
            "trajectory_nodes": trajectory,
        }

    def _route_after_pass2(state: DiscoveryGraphState) -> str:
        safety_raw = state.get("safety") or {}
        if safety_raw.get("outcome") == "emergency":
            return "emergency_response"

        if state.get("entry_mode") == "intake_edit":
            return "specialty_navigation"

        clarifications_used = int(state.get("clarification_turns_used", 0))
        needs_clarification = bool(state.get("needs_clarification", False))
        if needs_clarification and clarifications_used < active_bounds.max_clarification_turns:
            return "clarify"
        return "specialty_navigation"

    async def clarify(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "clarify"]
        clarifications_used = int(state.get("clarification_turns_used", 0)) + 1
        candidate = (
            state.get("clarification_question") or ""
        ).strip() or _DEFAULT_CLARIFICATION_PROMPT
        scan = safety_gateway.scan_assistant_prose(
            candidate,
            allowed_doctor_ids=(),
            allowed_doctor_names=(),
        )
        safe_question = candidate if scan.passed else _DEFAULT_CLARIFICATION_PROMPT
        return {
            "clarification_turns_used": clarifications_used,
            "awaiting_clarification": True,
            "assistant_text": safe_question,
            "guardrail_passed": scan.passed,
            "trajectory_nodes": trajectory,
        }

    async def specialty_navigation(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "specialty_navigation"]
        intake_raw = state.get("intake")
        intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
        message = state.get("user_message", "") if state.get("entry_mode") != "intake_edit" else ""

        det_result = safety_gateway.map_symptoms_to_specialties(intake, message=message)
        non_fallback = [item for item in det_result.items if not item.is_fallback]
        calls_used = int(state.get("llm_calls_used", 0))

        # Invoke constrained LLM tie-breaker only for multi-specialty ranking or unmapped phrasing
        should_rank_with_llm = len(non_fallback) == 0 or len(non_fallback) > 1
        final_card = det_result

        if should_rank_with_llm and calls_used < active_bounds.max_llm_calls:
            canonical_options = await catalog_gateway.list_canonical_specialties()
            canonical_by_code: dict[str, CanonicalSpecialtyOption] = {
                opt.code: opt for opt in canonical_options
            }
            if len(non_fallback) > 1:
                candidates = tuple(
                    canonical_by_code.get(
                        item.specialty_code,
                        CanonicalSpecialtyOption(
                            code=item.specialty_code,
                            display_name=item.display_name,
                            specialty_id=item.specialty_id,
                        ),
                    )
                    for item in non_fallback
                )
            else:
                candidates = canonical_options

            if candidates:
                isolated_xml = isolate_untrusted_patient_text(
                    message or ", ".join(intake.symptoms), tag="patient_message"
                )
                try:
                    ranking, calls_used = await _call_llm_bounded(
                        state,
                        active_bounds,
                        node_timeout_seconds=active_bounds.navigation_timeout_seconds,
                        max_transient_retries=active_bounds.max_transient_retries,
                        fn=lambda: model_provider.rank_specialties(
                            isolated_patient_xml=isolated_xml,
                            intake=intake,
                            candidate_specialties=candidates,
                            max_tokens=active_bounds.navigation_max_tokens,
                        ),
                    )
                    valid_codes = [
                        code
                        for code in dict.fromkeys(ranking.ranked_specialty_codes)
                        if code in canonical_by_code
                    ]
                    if valid_codes:
                        existing_by_code = {item.specialty_code: item for item in det_result.items}
                        ordered: list[SpecialtyItemPayload] = []
                        for idx, code in enumerate(valid_codes):
                            if code in existing_by_code:
                                ordered.append(existing_by_code[code])
                            else:
                                opt = canonical_by_code[code]
                                ordered.append(
                                    SpecialtyItemPayload(
                                        specialty_code=opt.code,
                                        specialty_id=opt.specialty_id,
                                        display_name=opt.display_name,
                                        weight="primary" if idx == 0 else "secondary",
                                        matched_mapping_ids=(),
                                        boosted_by_demographics=False,
                                        is_fallback=False,
                                    )
                                )
                        # Preserve remaining deterministic items and general_medicine fallback
                        for item in det_result.items:
                            if item.specialty_code not in {o.specialty_code for o in ordered}:
                                ordered.append(item)
                        if not any(o.specialty_code == "general_medicine" for o in ordered):
                            gp = canonical_by_code.get("general_medicine")
                            ordered.append(
                                SpecialtyItemPayload(
                                    specialty_code="general_medicine",
                                    specialty_id=gp.specialty_id if gp else None,
                                    display_name=gp.display_name if gp else "General Medicine",
                                    weight="secondary",
                                    matched_mapping_ids=(),
                                    boosted_by_demographics=False,
                                    is_fallback=True,
                                )
                            )
                        final_card = SpecialtiesCardPayload(
                            items=tuple(ordered),
                            fallback_included=any(
                                o.specialty_code == "general_medicine" for o in ordered
                            ),
                            uncertainty_note=det_result.uncertainty_note,
                        )
                except (TurnBudgetExceededError, ModelProviderError):
                    # Deterministic specialty navigation already succeeded; fall back gracefully.
                    pass

        return {
            "specialties": final_card.model_dump(mode="json"),
            "awaiting_clarification": False,
            "trajectory_nodes": trajectory,
            "llm_calls_used": calls_used,
        }

    async def catalog_search(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "catalog_search"]
        intake_raw = state.get("intake")
        intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
        specialties_raw = state.get("specialties") or {}
        specialty_codes = tuple(
            str(item["specialty_code"])
            for item in specialties_raw.get("items", ())
            if isinstance(item, dict) and item.get("specialty_code")
        )
        if not specialty_codes:
            specialty_codes = ("general_medicine",)

        shortlist = await catalog_gateway.search_doctors(
            specialty_codes=specialty_codes,
            district=intake.district,
            city=intake.city,
            day_of_week=intake.day_of_week,
            verified_only=intake.verified_only,
            limit=8,
        )
        return {
            "shortlist": shortlist.model_dump(mode="json"),
            "trajectory_nodes": trajectory,
        }

    async def response_synthesis(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "response_synthesis"]
        safety_raw = state.get("safety")
        intake_raw = state.get("intake")
        specialties_raw = state.get("specialties")
        shortlist_raw = state.get("shortlist")
        safety = (
            SafetyCardPayload.model_validate(safety_raw)
            if safety_raw is not None
            else SafetyCardPayload(outcome="routine")
        )
        intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
        specialties = (
            SpecialtiesCardPayload.model_validate(specialties_raw)
            if specialties_raw is not None
            else SpecialtiesCardPayload(
                items=(),
                fallback_included=True,
                uncertainty_note="",
            )
        )
        shortlist = (
            ShortlistCardPayload.model_validate(shortlist_raw)
            if shortlist_raw is not None
            else ShortlistCardPayload()
        )
        previous_violations = tuple(state.get("guardrail_violations", ()))
        isolated_xml = isolate_untrusted_patient_text(
            state.get("user_message", "") or ", ".join(intake.symptoms),
            tag="patient_message",
        )

        try:
            prose, calls_used = await _call_llm_bounded(
                state,
                active_bounds,
                node_timeout_seconds=active_bounds.synthesis_timeout_seconds,
                max_transient_retries=active_bounds.max_transient_retries,
                fn=lambda: model_provider.synthesize_response(
                    isolated_patient_xml=isolated_xml,
                    safety=safety,
                    intake=intake,
                    specialties=specialties,
                    shortlist=shortlist,
                    previous_violations=previous_violations,
                    max_tokens=active_bounds.synthesis_max_tokens,
                ),
            )
        except TurnBudgetExceededError:
            return _build_degraded_update(
                state,
                reason="turn_budget_exceeded",
                trajectory=trajectory,
                llm_calls_used=int(state.get("llm_calls_used", 0)),
            )
        except ModelProviderTimeoutError:
            return _build_degraded_update(
                state,
                reason="model_timeout",
                trajectory=trajectory,
                llm_calls_used=min(
                    active_bounds.max_llm_calls,
                    int(state.get("llm_calls_used", 0)) + 1,
                ),
            )
        except ModelProviderError:
            return _build_degraded_update(
                state,
                reason="model_unavailable",
                trajectory=trajectory,
                llm_calls_used=min(
                    active_bounds.max_llm_calls,
                    int(state.get("llm_calls_used", 0)) + 1,
                ),
            )

        return {
            "draft_assistant_text": prose,
            "trajectory_nodes": trajectory,
            "llm_calls_used": calls_used,
        }

    def _route_after_synthesis(state: DiscoveryGraphState) -> str:
        if state.get("degraded") is not None:
            return "degraded_response"
        return "prose_guardrail"

    async def prose_guardrail(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "prose_guardrail"]
        shortlist_raw = state.get("shortlist") or {}
        doctors = shortlist_raw.get("doctors", ())
        allowed_ids = [str(doc["doctor_id"]) for doc in doctors if "doctor_id" in doc]
        allowed_names = [str(doc["canonical_name"]) for doc in doctors if "canonical_name" in doc]

        draft = state.get("draft_assistant_text", "")
        scan = safety_gateway.scan_assistant_prose(
            draft,
            allowed_doctor_ids=allowed_ids,
            allowed_doctor_names=allowed_names,
        )
        if scan.passed:
            return {
                "assistant_text": draft,
                "guardrail_passed": True,
                "guardrail_violations": [],
                "trajectory_nodes": trajectory,
            }

        retries_used = int(state.get("guardrail_retries_used", 0))
        calls_used = int(state.get("llm_calls_used", 0))
        remaining = _remaining_turn_seconds(state, active_bounds)

        if (
            retries_used < active_bounds.max_prose_guardrail_retries
            and calls_used < active_bounds.max_llm_calls
            and remaining > 0
        ):
            return {
                "guardrail_retries_used": retries_used + 1,
                "guardrail_retried": True,
                "guardrail_passed": False,
                "guardrail_violations": list(scan.violations),
                "trajectory_nodes": trajectory,
            }

        # Fail closed with clinician-owned fallback copy
        return {
            "assistant_text": scan.fallback_copy or _DEFAULT_DEGRADED_MESSAGE,
            "guardrail_passed": False,
            "guardrail_violations": list(scan.violations),
            "trajectory_nodes": trajectory,
        }

    def _route_after_guardrail(state: DiscoveryGraphState) -> str:
        if state.get("guardrail_passed"):
            return END
        if state.get("assistant_text"):
            return END
        return "response_synthesis"

    async def emergency_response(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "emergency_response"]
        safety_raw = state.get("safety") or {}
        escalation_copy = safety_raw.get("escalation_copy") or _DEFAULT_EMERGENCY_FALLBACK
        return {
            "assistant_text": str(escalation_copy),
            "specialties": None,
            "shortlist": None,
            "awaiting_clarification": False,
            "guardrail_passed": True,
            "trajectory_nodes": trajectory,
        }

    async def degraded_response(state: DiscoveryGraphState) -> dict[str, Any]:
        trajectory = [*state.get("trajectory_nodes", []), "degraded_response"]
        degraded_raw = state.get("degraded") or {}
        message = str(degraded_raw.get("message") or _DEFAULT_DEGRADED_MESSAGE)
        return {
            "assistant_text": message,
            "guardrail_passed": True,
            "trajectory_nodes": trajectory,
        }

    builder: StateGraph[DiscoveryGraphState] = StateGraph(DiscoveryGraphState)
    builder.add_node("pass1_safety_gate", pass1_safety_gate)
    builder.add_node("intake_extract", intake_extract)
    builder.add_node("pass2_safety_gate", pass2_safety_gate)
    builder.add_node("clarify", clarify)
    builder.add_node("specialty_navigation", specialty_navigation)
    builder.add_node("catalog_search", catalog_search)
    builder.add_node("response_synthesis", response_synthesis)
    builder.add_node("prose_guardrail", prose_guardrail)
    builder.add_node("emergency_response", emergency_response)
    builder.add_node("degraded_response", degraded_response)

    builder.add_conditional_edges(
        START,
        _route_entry,
        {
            "pass1_safety_gate": "pass1_safety_gate",
            "pass2_safety_gate": "pass2_safety_gate",
        },
    )
    builder.add_conditional_edges(
        "pass1_safety_gate",
        _route_after_pass1,
        {
            "emergency_response": "emergency_response",
            "intake_extract": "intake_extract",
        },
    )
    builder.add_conditional_edges(
        "intake_extract",
        _route_after_intake,
        {
            "degraded_response": "degraded_response",
            "pass2_safety_gate": "pass2_safety_gate",
        },
    )
    builder.add_conditional_edges(
        "pass2_safety_gate",
        _route_after_pass2,
        {
            "emergency_response": "emergency_response",
            "clarify": "clarify",
            "specialty_navigation": "specialty_navigation",
        },
    )
    builder.add_edge("clarify", END)
    builder.add_edge("specialty_navigation", "catalog_search")
    builder.add_edge("catalog_search", "response_synthesis")
    builder.add_conditional_edges(
        "response_synthesis",
        _route_after_synthesis,
        {
            "degraded_response": "degraded_response",
            "prose_guardrail": "prose_guardrail",
        },
    )
    builder.add_conditional_edges(
        "prose_guardrail",
        _route_after_guardrail,
        {
            "response_synthesis": "response_synthesis",
            END: END,
        },
    )
    builder.add_edge("emergency_response", END)
    builder.add_edge("degraded_response", END)

    return builder.compile(checkpointer=checkpointer)


def build_turn_input(
    *,
    user_message: str,
    entry_mode: EntryModeStr = "message",
    edited_intake: DiscoveryIntake | None = None,
) -> DiscoveryGraphState:
    """Create a fresh per-turn state payload while preserving checkpointed thread memory."""
    payload: DiscoveryGraphState = {
        "user_message": user_message,
        "entry_mode": entry_mode,
        "edited_intake": edited_intake.model_dump(mode="json") if edited_intake else None,
        "turn_started_at": time.monotonic(),
        "safety": None,
        "specialties": None,
        "shortlist": None,
        "degraded": None,
        "draft_assistant_text": "",
        "assistant_text": "",
        "clarification_question": None,
        "needs_clarification": False,
        "trajectory_nodes": [],
        "llm_calls_used": 0,
        "guardrail_retries_used": 0,
        "guardrail_violations": [],
        "guardrail_passed": False,
        "guardrail_retried": False,
        "degraded_reason": None,
    }
    return payload


async def run_graph_turn(
    compiled_graph: Any,
    *,
    thread_id: str,
    user_message: str,
    entry_mode: EntryModeStr = "message",
    edited_intake: DiscoveryIntake | None = None,
    run_metadata: dict[str, Any] | None = None,
) -> DiscoveryTurnResult:
    """Invoke a compiled discovery StateGraph for one turn on `thread_id`."""
    turn_input = build_turn_input(
        user_message=user_message,
        entry_mode=entry_mode,
        edited_intake=edited_intake,
    )
    config: dict[str, Any] = {
        "configurable": {"thread_id": thread_id},
        "metadata": {"thread_id": thread_id, **(run_metadata or {})},
    }
    raw = cast(DiscoveryGraphState, await compiled_graph.ainvoke(turn_input, config=config))

    safety_raw = raw.get("safety")
    safety = (
        SafetyCardPayload.model_validate(safety_raw)
        if safety_raw is not None
        else SafetyCardPayload(outcome="routine")
    )
    intake_raw = raw.get("intake")
    intake = DiscoveryIntake.model_validate(intake_raw) if intake_raw else DiscoveryIntake()
    specialties_raw = raw.get("specialties")
    specialties = (
        SpecialtiesCardPayload.model_validate(specialties_raw)
        if specialties_raw is not None
        else None
    )
    shortlist_raw = raw.get("shortlist")
    shortlist = (
        ShortlistCardPayload.model_validate(shortlist_raw) if shortlist_raw is not None else None
    )
    degraded_raw = raw.get("degraded")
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
        assistant_text=raw.get("assistant_text", ""),
        trajectory_nodes=tuple(raw.get("trajectory_nodes", ())),
        clarification_turns_used=int(raw.get("clarification_turns_used", 0)),
        awaiting_clarification=bool(raw.get("awaiting_clarification", False)),
        llm_calls_used=int(raw.get("llm_calls_used", 0)),
        guardrail_passed=bool(raw.get("guardrail_passed", False)),
        guardrail_retried=bool(raw.get("guardrail_retried", False)),
        guardrail_violations=tuple(raw.get("guardrail_violations", ())),
        ruleset_version=raw.get("ruleset_version"),
        degraded_reason=raw.get("degraded_reason"),
    )

"""Deterministic dual-pass Safety Gate and symptom-to-specialty evaluator."""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.modules.safety.domain.models import (
    AgeBand,
    AllOfPredicate,
    AnyOfPredicate,
    ClinicalRulesetRecord,
    CopySlotName,
    FieldEqPredicate,
    FieldGtePredicate,
    FieldInPredicate,
    FieldLtePredicate,
    MappingWeight,
    NotPredicate,
    PhraseAnyPredicate,
    PredicateNode,
    PregnancyStatus,
    RedFlagRule,
    RulePassScope,
    RulesetStatus,
    SafetyEvaluationResult,
    SafetyOutcome,
    SpecialtyMatch,
    SpecialtyNavigationResult,
    StructuredIntake,
)

HARDCODED_EMERGENCY_FALLBACK_COPY = (
    "We could not complete a safety check right now. If you or someone with you may have a "
    "medical emergency, please call 1990 (Suwa Seriya ambulance service) immediately or go to "
    "the nearest Emergency Treatment Unit (ETU). If you are in emotional distress or thinking "
    "about self-harm, call 1926 (National Mental Health Helpline) or 1990 right away."
)

HARDCODED_PROSE_FALLBACK_COPY = (
    "Here are relevant doctors and published channeling schedules based on your request. "
    "MediBridge AI does not provide medical diagnoses or prescriptions. Please consult a "
    "qualified doctor, or call 1990 (Suwa Seriya) / visit the nearest ETU if your symptoms "
    "are urgent."
)

SPECIALTY_UNCERTAINTY_NOTE = (
    "These specialty suggestions are not a medical diagnosis. If you are unsure which "
    "specialist to see first, a General Physician (General Medicine) is a safe starting point."
)

_CLAUSE_SPLIT_RE = re.compile(r"[,.;!?]+|\b(?:but|however|although)\b")
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

_NEGATION_WINDOW_TOKENS = 3
_SINGLE_NEGATION_CUES: frozenset[str] = frozenset(
    {"no", "not", "without", "never", "denies", "denied"}
)
_MULTI_NEGATION_CUES: tuple[tuple[str, ...], ...] = (
    ("don't", "have"),
    ("do", "not", "have"),
)

_OUTCOME_RANK: dict[SafetyOutcome, int] = {
    SafetyOutcome.ROUTINE: 0,
    SafetyOutcome.URGENT_SAME_DAY: 1,
    SafetyOutcome.EMERGENCY: 2,
}


def normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace for deterministic lexical matching."""
    return " ".join(text.strip().lower().split())


def split_clauses(normalized_text: str) -> list[list[str]]:
    """Split normalized text into tokenized clauses."""
    clauses: list[list[str]] = []
    for raw_clause in _CLAUSE_SPLIT_RE.split(normalized_text):
        tokens = _TOKEN_RE.findall(raw_clause)
        if tokens:
            clauses.append(tokens)
    return clauses


def _has_negation_in_window(window: Sequence[str]) -> bool:
    for token in window:
        if token in _SINGLE_NEGATION_CUES:
            return True
    window_len = len(window)
    for cue in _MULTI_NEGATION_CUES:
        cue_len = len(cue)
        if cue_len <= window_len:
            for start in range(window_len - cue_len + 1):
                if tuple(window[start : start + cue_len]) == cue:
                    return True
    return False


def matches_phrase_with_negation(clauses: Sequence[Sequence[str]], phrase: str) -> bool:
    """Return True if phrase appears in any clause without a 3-token pre-phrase negation."""
    phrase_tokens = _TOKEN_RE.findall(phrase.lower())
    if not phrase_tokens:
        return False
    phrase_len = len(phrase_tokens)
    for clause_tokens in clauses:
        clause_len = len(clause_tokens)
        if clause_len < phrase_len:
            continue
        for idx in range(clause_len - phrase_len + 1):
            if list(clause_tokens[idx : idx + phrase_len]) == phrase_tokens:
                window_start = max(0, idx - _NEGATION_WINDOW_TOKENS)
                window = clause_tokens[window_start:idx]
                if not _has_negation_in_window(window):
                    return True
    return False


def _match_phrase_any(
    phrases: Sequence[str],
    clauses: Sequence[Sequence[str]],
    intake: StructuredIntake | None,
) -> bool:
    for phrase in phrases:
        if clauses and matches_phrase_with_negation(clauses, phrase):
            return True
        if intake is not None and intake.symptoms:
            normalized_phrase = normalize_text(phrase)
            for symptom in intake.symptoms:
                if normalized_phrase == symptom or normalized_phrase in symptom:
                    return True
    return False


def _evaluate_field_in(spec_field: str, values: tuple[str, ...], intake: StructuredIntake) -> bool:
    if spec_field == "symptoms":
        symptom_set = set(intake.symptoms)
        return any(v in symptom_set or any(v in s for s in symptom_set) for v in values)
    raw_value = getattr(intake, spec_field)
    if raw_value is None:
        return False
    return str(raw_value).lower() in values


def _evaluate_field_eq(
    spec_field: str,
    target_value: str | bool | int | float,
    intake: StructuredIntake,
) -> bool:
    if spec_field == "symptoms":
        target_norm = normalize_text(str(target_value))
        return target_norm in intake.symptoms
    if spec_field == "is_pregnant" and isinstance(target_value, bool):
        expected = PregnancyStatus.TRUE if target_value else PregnancyStatus.FALSE
        return intake.is_pregnant == expected
    if spec_field == "duration_hours":
        if intake.duration_hours is None:
            return False
        return float(intake.duration_hours) == float(target_value)
    raw_value = getattr(intake, spec_field)
    if raw_value is None:
        return False
    return str(raw_value).lower() == str(target_value).strip().lower()


def _evaluate_predicate(
    node: PredicateNode,
    clauses: Sequence[Sequence[str]],
    intake: StructuredIntake | None,
) -> bool:
    if isinstance(node, PhraseAnyPredicate):
        return _match_phrase_any(node.phrase_any, clauses, intake)
    if isinstance(node, AllOfPredicate):
        return all(_evaluate_predicate(child, clauses, intake) for child in node.all_of)
    if isinstance(node, AnyOfPredicate):
        return any(_evaluate_predicate(child, clauses, intake) for child in node.any_of)
    if isinstance(node, NotPredicate):
        return not _evaluate_predicate(node.not_, clauses, intake)

    if intake is None:
        return False

    if isinstance(node, FieldInPredicate):
        return _evaluate_field_in(node.field_in.field, node.field_in.values, intake)
    if isinstance(node, FieldEqPredicate):
        return _evaluate_field_eq(node.field_eq.field, node.field_eq.value, intake)
    if isinstance(node, FieldGtePredicate):
        return intake.duration_hours is not None and intake.duration_hours >= node.field_gte.value
    if isinstance(node, FieldLtePredicate):
        return intake.duration_hours is not None and intake.duration_hours <= node.field_lte.value
    return False


def _fail_closed_result(ruleset_version: str | None = None) -> SafetyEvaluationResult:
    return SafetyEvaluationResult(
        outcome=SafetyOutcome.EMERGENCY,
        matched_rule_ids=("fail_closed_fallback",),
        copy_slot="emergency_default",
        escalation_copy=HARDCODED_EMERGENCY_FALLBACK_COPY,
        watermark_unreviewed=False,
        unreviewed_notice=None,
        ruleset_version=ruleset_version,
        fail_closed=True,
    )


def _resolve_matches(
    matched_rules: list[RedFlagRule],
    ruleset: ClinicalRulesetRecord,
) -> SafetyEvaluationResult:
    copy_slots = ruleset.payload.clinical_copy
    is_draft = ruleset.status == RulesetStatus.DRAFT
    unreviewed_notice = copy_slots.unreviewed_dev_notice if is_draft else None

    if not matched_rules:
        return SafetyEvaluationResult(
            outcome=SafetyOutcome.ROUTINE,
            matched_rule_ids=(),
            copy_slot=None,
            escalation_copy=None,
            watermark_unreviewed=is_draft,
            unreviewed_notice=unreviewed_notice,
            ruleset_version=ruleset.version,
            fail_closed=False,
        )

    matched_rules.sort(
        key=lambda r: (
            -_OUTCOME_RANK[r.outcome],
            0 if r.copy_slot == "emergency_self_harm" else 1,
            -r.priority,
            r.rule_id,
        )
    )
    winning_rule = matched_rules[0]
    matched_ids = tuple(r.rule_id for r in matched_rules)

    if winning_rule.outcome == SafetyOutcome.EMERGENCY:
        if any(r.copy_slot == "emergency_self_harm" for r in matched_rules):
            slot: CopySlotName = "emergency_self_harm"
        else:
            slot = winning_rule.copy_slot or "emergency_default"
    else:
        slot = winning_rule.copy_slot or "urgent_same_day_banner"

    escalation_copy = getattr(copy_slots, slot)
    return SafetyEvaluationResult(
        outcome=winning_rule.outcome,
        matched_rule_ids=matched_ids,
        copy_slot=slot,
        escalation_copy=escalation_copy,
        watermark_unreviewed=is_draft,
        unreviewed_notice=unreviewed_notice,
        ruleset_version=ruleset.version,
        fail_closed=False,
    )


def _validate_ruleset_usable(
    ruleset: ClinicalRulesetRecord | None,
    *,
    allow_draft: bool,
) -> bool:
    if ruleset is None:
        return False
    if ruleset.status == RulesetStatus.ACTIVE:
        return True
    return ruleset.status == RulesetStatus.DRAFT and allow_draft


def evaluate_pass1_safety(
    message: str,
    ruleset: ClinicalRulesetRecord | None,
    *,
    allow_draft: bool = False,
) -> SafetyEvaluationResult:
    """Pass 1 pre-LLM lexical Safety Gate with 3-token same-clause negation window."""
    if not _validate_ruleset_usable(ruleset, allow_draft=allow_draft):
        return _fail_closed_result(ruleset.version if ruleset is not None else None)
    assert ruleset is not None

    try:
        normalized = normalize_text(message)
        clauses = split_clauses(normalized)
        matched: list[RedFlagRule] = []
        for rule in ruleset.payload.red_flag_rules:
            if rule.applies_to not in (RulePassScope.PASS1_LEXICAL, RulePassScope.BOTH):
                continue
            if _evaluate_predicate(rule.predicate, clauses, None):
                matched.append(rule)
        return _resolve_matches(matched, ruleset)
    except Exception:
        return _fail_closed_result(ruleset.version)


def evaluate_pass2_safety(
    intake: StructuredIntake,
    ruleset: ClinicalRulesetRecord | None,
    *,
    message: str = "",
    allow_draft: bool = False,
) -> SafetyEvaluationResult:
    """Pass 2 deterministic Safety Gate over typed Structured Intake predicates."""
    if not _validate_ruleset_usable(ruleset, allow_draft=allow_draft):
        return _fail_closed_result(ruleset.version if ruleset is not None else None)
    assert ruleset is not None

    try:
        normalized = normalize_text(message)
        clauses = split_clauses(normalized) if normalized else []
        matched: list[RedFlagRule] = []
        for rule in ruleset.payload.red_flag_rules:
            if rule.applies_to not in (RulePassScope.PASS2_STRUCTURED, RulePassScope.BOTH):
                continue
            if _evaluate_predicate(rule.predicate, clauses, intake):
                matched.append(rule)
        return _resolve_matches(matched, ruleset)
    except Exception:
        return _fail_closed_result(ruleset.version)


def map_symptoms_to_specialties(
    intake: StructuredIntake,
    ruleset: ClinicalRulesetRecord,
    *,
    message: str = "",
) -> SpecialtyNavigationResult:
    """Deterministic symptom-to-specialty mapping with demographic boosts and GP fallback."""
    clauses = split_clauses(normalize_text(message)) if message else []
    symptom_set = set(intake.symptoms)

    matched_by_code: dict[str, dict[str, object]] = {}
    specialty_id_by_code: dict[str, object] = {}

    for mapping in ruleset.payload.symptom_specialty_mappings:
        if mapping.specialty_id is not None:
            specialty_id_by_code[mapping.specialty_code] = mapping.specialty_id

        phrase_hit = any(matches_phrase_with_negation(clauses, p) for p in mapping.phrases)
        tag_hit = any(
            tag in symptom_set or any(tag in s for s in symptom_set) for tag in mapping.symptom_tags
        )
        symptom_phrase_hit = any(
            p in symptom_set or any(p in s for s in symptom_set) for p in mapping.phrases
        )
        if not (phrase_hit or tag_hit or symptom_phrase_hit):
            continue

        entry = matched_by_code.setdefault(
            mapping.specialty_code,
            {
                "specialty_id": mapping.specialty_id,
                "weight": mapping.weight,
                "mapping_ids": [],
                "boosted": False,
            },
        )
        mapping_ids: list[str] = entry["mapping_ids"]  # type: ignore[assignment]
        mapping_ids.append(mapping.mapping_id)
        if mapping.weight == MappingWeight.PRIMARY:
            entry["weight"] = MappingWeight.PRIMARY
        if entry["specialty_id"] is None and mapping.specialty_id is not None:
            entry["specialty_id"] = mapping.specialty_id

    # Deterministic demographic boosts
    if intake.age_band in (AgeBand.INFANT_UNDER_1, AgeBand.CHILD_1_TO_12):
        entry = matched_by_code.setdefault(
            "paediatrics",
            {
                "specialty_id": specialty_id_by_code.get("paediatrics"),
                "weight": MappingWeight.PRIMARY,
                "mapping_ids": [],
                "boosted": True,
            },
        )
        entry["weight"] = MappingWeight.PRIMARY
        entry["boosted"] = True

    if intake.is_pregnant == PregnancyStatus.TRUE:
        entry = matched_by_code.setdefault(
            "obstetrics_gynaecology",
            {
                "specialty_id": specialty_id_by_code.get("obstetrics_gynaecology"),
                "weight": MappingWeight.PRIMARY,
                "mapping_ids": [],
                "boosted": True,
            },
        )
        entry["weight"] = MappingWeight.PRIMARY
        entry["boosted"] = True

    matches: list[SpecialtyMatch] = []
    for code, entry in matched_by_code.items():
        matches.append(
            SpecialtyMatch(
                specialty_code=code,
                specialty_id=entry["specialty_id"],  # type: ignore[arg-type]
                weight=entry["weight"],  # type: ignore[arg-type]
                matched_mapping_ids=tuple(entry["mapping_ids"]),  # type: ignore[arg-type]
                boosted_by_demographics=bool(entry["boosted"]),
                is_fallback=False,
            )
        )

    matches.sort(
        key=lambda m: (
            0 if m.boosted_by_demographics else 1,
            0 if m.weight == MappingWeight.PRIMARY else 1,
            -len(m.matched_mapping_ids),
            m.specialty_code,
        )
    )

    fallback_included = False
    if not any(m.specialty_code == "general_medicine" for m in matches):
        matches.append(
            SpecialtyMatch(
                specialty_code="general_medicine",
                specialty_id=specialty_id_by_code.get("general_medicine"),  # type: ignore[arg-type]
                weight=MappingWeight.SECONDARY,
                matched_mapping_ids=(),
                boosted_by_demographics=False,
                is_fallback=True,
            )
        )
        fallback_included = True

    return SpecialtyNavigationResult(
        matches=tuple(matches),
        fallback_included=fallback_included,
        uncertainty_note=SPECIALTY_UNCERTAINTY_NOTE,
    )

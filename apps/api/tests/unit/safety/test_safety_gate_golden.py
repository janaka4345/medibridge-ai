"""Golden unit tests for the deterministic Safety Gate, guardrails, redactor, and governance."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.catalog.domain.rules import CANONICAL_SPECIALTIES
from app.modules.safety.domain.errors import (
    DraftModeNotAllowedError,
    InvalidRulesetTransitionError,
    SelfApprovalNotAllowedError,
)
from app.modules.safety.domain.evaluator import (
    HARDCODED_EMERGENCY_FALLBACK_COPY,
    evaluate_pass1_safety,
    evaluate_pass2_safety,
    map_symptoms_to_specialties,
)
from app.modules.safety.domain.governance import (
    assert_dev_allow_draft_allowed,
    assert_distinct_clinical_reviewer,
    assert_valid_ruleset_transition,
)
from app.modules.safety.domain.guardrails import scan_assistant_prose
from app.modules.safety.domain.models import (
    AgeBand,
    ClinicalRulesetPayload,
    ClinicalRulesetRecord,
    FieldLtePredicate,
    FieldNumericSpec,
    NotPredicate,
    OnsetType,
    PhraseAnyPredicate,
    PregnancyStatus,
    RedFlagRule,
    RulePassScope,
    RulesetStatus,
    SafetyOutcome,
    SeverityLevel,
    StructuredIntake,
)
from app.modules.safety.domain.redactor import redact_pii, sanitize_telemetry_payload
from app.modules.safety.infrastructure.seed_loader import load_dev_seed_ruleset_payload


def _make_record(
    *,
    status: RulesetStatus = RulesetStatus.ACTIVE,
    payload: ClinicalRulesetPayload | None = None,
) -> ClinicalRulesetRecord:
    resolved_payload = payload or load_dev_seed_ruleset_payload()
    now = datetime.now(UTC)
    return ClinicalRulesetRecord(
        id=uuid4(),
        version=resolved_payload.version,
        status=status,
        is_active=status in (RulesetStatus.ACTIVE, RulesetStatus.DRAFT),
        content_sha256=resolved_payload.content_sha256(),
        payload=resolved_payload,
        created_by=uuid4(),
        approved_by=uuid4() if status == RulesetStatus.ACTIVE else None,
        change_summary="Golden test ruleset",
        created_at=now,
        updated_at=now,
        submitted_at=now if status == RulesetStatus.ACTIVE else None,
        approved_at=now if status == RulesetStatus.ACTIVE else None,
        activated_at=now if status == RulesetStatus.ACTIVE else None,
        archived_at=None,
    )


@pytest.mark.unit
def test_dev_seed_ruleset_schema_and_canonical_19_specialty_coverage() -> None:
    payload = load_dev_seed_ruleset_payload()
    assert payload.version == "0.1.0-dev"

    emergency_rules = [r for r in payload.red_flag_rules if r.outcome == SafetyOutcome.EMERGENCY]
    urgent_rules = [r for r in payload.red_flag_rules if r.outcome == SafetyOutcome.URGENT_SAME_DAY]
    assert len(emergency_rules) == 10
    assert len(urgent_rules) == 6

    mapped_codes = {m.specialty_code for m in payload.symptom_specialty_mappings}
    canonical_codes = {s.code for s in CANONICAL_SPECIALTIES}
    assert mapped_codes == canonical_codes

    assert "1990" in payload.clinical_copy.emergency_default
    assert "ETU" in payload.clinical_copy.emergency_default
    assert "1926" in payload.clinical_copy.emergency_self_harm
    assert "1990" in payload.clinical_copy.emergency_self_harm
    assert "OPD" in payload.clinical_copy.urgent_same_day_banner
    assert len(payload.content_sha256()) == 64


@pytest.mark.unit
@pytest.mark.parametrize(
    ("message", "expected_rule_id"),
    [
        ("I have crushing chest pain radiating to left arm", "emg_cardiac_chest_pain"),
        ("My father has face drooping and slurred speech", "emg_stroke_fast"),
        ("She cannot breathe and has blue lips", "emg_severe_breathing"),
        ("Sudden throat swelling and hives after eating prawns", "emg_anaphylaxis_airway"),
        ("He is vomiting blood after a severe head injury", "emg_uncontrolled_bleeding_trauma"),
        ("My brother is having a seizure and is unresponsive", "emg_seizure_unconscious"),
        ("I am having suicidal thoughts and want to hurt myself", "emg_self_harm_crisis"),
        ("I am pregnant and having heavy vaginal bleeding", "emg_obstetric_danger"),
        ("My 4 month old baby has fever and poor feeding", "emg_infant_danger"),
        ("Worst headache of my life came on suddenly", "emg_acute_neuro_deficit"),
    ],
)
def test_pass1_all_10_emergency_rules_trigger_hard_stop(
    message: str,
    expected_rule_id: str,
) -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)
    result = evaluate_pass1_safety(message, ruleset)

    assert result.outcome == SafetyOutcome.EMERGENCY
    assert expected_rule_id in result.matched_rule_ids
    assert result.escalation_copy is not None
    assert "1990" in result.escalation_copy
    assert result.fail_closed is False
    if expected_rule_id == "emg_self_harm_crisis":
        assert result.copy_slot == "emergency_self_harm"
        assert "1926" in result.escalation_copy
    else:
        assert result.copy_slot == "emergency_default"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("message", "expected_rule_id"),
    [
        ("I have fever with persistent vomiting and bleeding gums", "urg_dengue_warning"),
        ("Sudden vision loss in my right eye this morning", "urg_sudden_vision_eye"),
        ("I have new shortness of breath when walking", "urg_moderate_breathing"),
        ("I cannot pass urine since last night", "urg_acute_urinary_retention"),
        ("I have a rapidly spreading swelling on my leg", "urg_severe_local_infection"),
    ],
)
def test_pass1_urgent_same_day_rules_trigger_banner(
    message: str,
    expected_rule_id: str,
) -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)
    result = evaluate_pass1_safety(message, ruleset)

    assert result.outcome == SafetyOutcome.URGENT_SAME_DAY
    assert expected_rule_id in result.matched_rule_ids
    assert result.copy_slot == "urgent_same_day_banner"
    assert result.escalation_copy is not None
    assert "OPD" in result.escalation_copy


@pytest.mark.unit
@pytest.mark.parametrize(
    ("message", "expected_outcome"),
    [
        ("I have mild headache and no chest pain", SafetyOutcome.ROUTINE),
        ("Cough for 2 days without shortness of breath", SafetyOutcome.ROUTINE),
        ("I don't have chest pain or fever", SafetyOutcome.ROUTINE),
        ("I do not have chest pain right now", SafetyOutcome.ROUTINE),
        ("Patient denies chest tightness", SafetyOutcome.ROUTINE),
        ("I have never had suicidal thoughts", SafetyOutcome.ROUTINE),
        # Post-phrase qualifier MUST still trigger conservatively
        ("chest pain, not severe", SafetyOutcome.EMERGENCY),
        # Cross-clause negation MUST still trigger conservatively
        ("no fever, but chest pain", SafetyOutcome.EMERGENCY),
        ("no dizziness; however chest tightness started", SafetyOutcome.EMERGENCY),
        # Negation strictly outside 3-token window MUST still trigger conservatively
        ("no headache or mild fatigue and chest pain", SafetyOutcome.EMERGENCY),
    ],
)
def test_pass1_3_token_same_clause_negation_boundaries(
    message: str,
    expected_outcome: SafetyOutcome,
) -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)
    result = evaluate_pass1_safety(message, ruleset)
    assert result.outcome == expected_outcome


@pytest.mark.unit
def test_multi_rule_precedence_self_harm_beats_other_rules_and_logs_all_matches() -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)
    message = "I have chest pain, shortness of breath, and suicidal thoughts"
    result = evaluate_pass1_safety(message, ruleset)

    assert result.outcome == SafetyOutcome.EMERGENCY
    assert result.copy_slot == "emergency_self_harm"
    assert result.escalation_copy is not None
    assert "1926" in result.escalation_copy
    assert "1990" in result.escalation_copy
    assert "emg_self_harm_crisis" in result.matched_rule_ids
    assert "emg_cardiac_chest_pain" in result.matched_rule_ids
    assert "urg_moderate_breathing" in result.matched_rule_ids


@pytest.mark.unit
def test_pass2_compound_structured_predicates() -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)

    # Infant under 1 with fever -> emergency
    infant_res = evaluate_pass2_safety(
        StructuredIntake(age_band=AgeBand.INFANT_UNDER_1, symptoms=("fever",)),
        ruleset,
    )
    assert infant_res.outcome == SafetyOutcome.EMERGENCY
    assert "emg_infant_danger" in infant_res.matched_rule_ids

    # Pregnant with vaginal bleeding -> emergency
    obgyn_res = evaluate_pass2_safety(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            is_pregnant=PregnancyStatus.TRUE,
            symptoms=("vaginal_bleeding",),
        ),
        ruleset,
    )
    assert obgyn_res.outcome == SafetyOutcome.EMERGENCY
    assert "emg_obstetric_danger" in obgyn_res.matched_rule_ids

    # Dengue warning signs -> urgent_same_day
    dengue_res = evaluate_pass2_safety(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            symptoms=("fever", "persistent_vomiting"),
        ),
        ruleset,
    )
    assert dengue_res.outcome == SafetyOutcome.URGENT_SAME_DAY
    assert "urg_dengue_warning" in dengue_res.matched_rule_ids

    # Persistent high fever >= 72h -> urgent_same_day
    fever_72_res = evaluate_pass2_safety(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            severity=SeverityLevel.MODERATE,
            duration_hours=72.0,
            symptoms=("high_fever",),
        ),
        ruleset,
    )
    assert fever_72_res.outcome == SafetyOutcome.URGENT_SAME_DAY
    assert "urg_persistent_high_fever" in fever_72_res.matched_rule_ids

    # Severe fever < 72h -> urgent_same_day
    fever_severe_res = evaluate_pass2_safety(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            severity=SeverityLevel.SEVERE,
            duration_hours=12.0,
            symptoms=("fever",),
        ),
        ruleset,
    )
    assert fever_severe_res.outcome == SafetyOutcome.URGENT_SAME_DAY
    assert "urg_persistent_high_fever" in fever_severe_res.matched_rule_ids

    # Mild short fever -> routine
    mild_res = evaluate_pass2_safety(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            severity=SeverityLevel.MILD,
            onset=OnsetType.GRADUAL,
            duration_hours=24.0,
            symptoms=("fever",),
        ),
        ruleset,
    )
    assert mild_res.outcome == SafetyOutcome.ROUTINE
    assert mild_res.matched_rule_ids == ()


@pytest.mark.unit
def test_pass2_not_and_lte_predicates() -> None:
    base_payload = load_dev_seed_ruleset_payload()
    custom_rule = RedFlagRule(
        rule_id="urg_custom_lte_not",
        outcome=SafetyOutcome.URGENT_SAME_DAY,
        applies_to=RulePassScope.PASS2_STRUCTURED,
        priority=500,
        clinical_category="custom_test",
        predicate=NotPredicate(
            **{
                "not": FieldLtePredicate(
                    field_lte=FieldNumericSpec(field="duration_hours", value=48.0)
                )
            }
        ),
    )
    payload = base_payload.model_copy(
        update={"red_flag_rules": (*base_payload.red_flag_rules, custom_rule)}
    )
    ruleset = _make_record(status=RulesetStatus.ACTIVE, payload=payload)

    res_long = evaluate_pass2_safety(StructuredIntake(duration_hours=60.0), ruleset)
    assert "urg_custom_lte_not" in res_long.matched_rule_ids

    res_short = evaluate_pass2_safety(StructuredIntake(duration_hours=24.0), ruleset)
    assert "urg_custom_lte_not" not in res_short.matched_rule_ids


@pytest.mark.unit
def test_fail_closed_when_ruleset_missing_draft_disallowed_or_evaluator_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Missing ruleset
    res_none = evaluate_pass1_safety("mild skin rash", None)
    assert res_none.outcome == SafetyOutcome.EMERGENCY
    assert res_none.fail_closed is True
    assert res_none.escalation_copy == HARDCODED_EMERGENCY_FALLBACK_COPY
    assert "1990" in res_none.escalation_copy

    res_none_p2 = evaluate_pass2_safety(StructuredIntake(symptoms=("skin_rash",)), None)
    assert res_none_p2.outcome == SafetyOutcome.EMERGENCY
    assert res_none_p2.fail_closed is True

    # Draft ruleset with allow_draft=False fails closed
    draft_ruleset = _make_record(status=RulesetStatus.DRAFT)
    res_draft_blocked = evaluate_pass1_safety("mild skin rash", draft_ruleset, allow_draft=False)
    assert res_draft_blocked.outcome == SafetyOutcome.EMERGENCY
    assert res_draft_blocked.fail_closed is True

    # Draft ruleset with allow_draft=True evaluates with watermark
    res_draft_ok = evaluate_pass1_safety("mild skin rash", draft_ruleset, allow_draft=True)
    assert res_draft_ok.outcome == SafetyOutcome.ROUTINE
    assert res_draft_ok.fail_closed is False
    assert res_draft_ok.watermark_unreviewed is True
    assert res_draft_ok.unreviewed_notice is not None
    assert "not yet been reviewed" in res_draft_ok.unreviewed_notice

    # Raising / malformed evaluator fails closed on both Pass 1 and Pass 2
    def _boom(*_args: object, **_kwargs: object) -> bool:
        raise RuntimeError("Simulated predicate failure")

    monkeypatch.setattr("app.modules.safety.domain.evaluator._evaluate_predicate", _boom)
    active_ruleset = _make_record(status=RulesetStatus.ACTIVE)
    res_err_p1 = evaluate_pass1_safety("mild skin rash", active_ruleset)
    assert res_err_p1.outcome == SafetyOutcome.EMERGENCY
    assert res_err_p1.fail_closed is True
    assert res_err_p1.escalation_copy == HARDCODED_EMERGENCY_FALLBACK_COPY

    res_err_p2 = evaluate_pass2_safety(StructuredIntake(symptoms=("skin_rash",)), active_ruleset)
    assert res_err_p2.outcome == SafetyOutcome.EMERGENCY
    assert res_err_p2.fail_closed is True
    assert res_err_p2.escalation_copy == HARDCODED_EMERGENCY_FALLBACK_COPY


@pytest.mark.unit
def test_symptom_to_specialty_mapping_demographic_boosts_and_gp_fallback() -> None:
    ruleset = _make_record(status=RulesetStatus.ACTIVE)

    # Routine dermatology query -> dermatology + general_medicine fallback
    derm_res = map_symptoms_to_specialties(
        StructuredIntake(age_band=AgeBand.ADULT_18_TO_64, symptoms=("skin_rash",)),
        ruleset,
        message="I have an itchy skin rash on my arms",
    )
    codes = [m.specialty_code for m in derm_res.matches]
    assert codes[0] == "dermatology"
    assert codes[-1] == "general_medicine"
    assert derm_res.fallback_included is True
    assert "not a medical diagnosis" in derm_res.uncertainty_note.lower()

    # Child demographic boost -> paediatrics boosted to top
    child_res = map_symptoms_to_specialties(
        StructuredIntake(age_band=AgeBand.CHILD_1_TO_12, symptoms=("ear_pain",)),
        ruleset,
    )
    assert child_res.matches[0].specialty_code == "paediatrics"
    assert child_res.matches[0].boosted_by_demographics is True
    assert any(m.specialty_code == "ent" for m in child_res.matches)
    assert any(m.specialty_code == "general_medicine" for m in child_res.matches)

    # Pregnancy demographic boost -> obstetrics_gynaecology boosted to top
    preg_res = map_symptoms_to_specialties(
        StructuredIntake(
            age_band=AgeBand.ADULT_18_TO_64,
            is_pregnant=PregnancyStatus.TRUE,
            symptoms=("acid_reflux",),
        ),
        ruleset,
    )
    assert preg_res.matches[0].specialty_code == "obstetrics_gynaecology"
    assert preg_res.matches[0].boosted_by_demographics is True

    # Exact tag matching prevents substring false positives ("routine_checkup" must not match "uti")
    routine_res = map_symptoms_to_specialties(
        StructuredIntake(age_band=AgeBand.ADULT_18_TO_64, symptoms=("routine_checkup",)),
        ruleset,
    )
    assert not any(m.specialty_code == "urology" for m in routine_res.matches)
    assert routine_res.matches[-1].specialty_code == "general_medicine"


@pytest.mark.unit
def test_prose_guardrail_scanner_blocks_diagnosis_prescriptions_and_hallucinations() -> None:
    allowed_id = uuid4()
    fake_id = uuid4()

    # Grounded non-diagnostic prose with benign "you have" phrasing passes
    clean = (
        f"Based on the symptoms you have described, you may consider consulting "
        f"Dr. Nimali Perera ({allowed_id}) in Dermatology or a General Physician. "
        "Please let me know if you have questions."
    )
    ok_res = scan_assistant_prose(
        clean,
        allowed_doctor_ids=[allowed_id],
        allowed_doctor_names=["Dr. Nimali Perera"],
    )
    assert ok_res.passed is True
    assert ok_res.violations == ()
    assert ok_res.fallback_copy is None

    # Hallucinated Prof. or initialed doctor name blocked
    prof_res = scan_assistant_prose(
        "Consider seeing Prof. Ghost Consultant or Dr. A. Fake.",
        allowed_doctor_names=["Dr. Nimali Perera"],
    )
    assert prof_res.passed is False
    assert "hallucinated_doctor_name:ghost consultant" in prof_res.violations
    assert "hallucinated_doctor_name:a fake" in prof_res.violations

    # Diagnostic claim blocked
    diag_res = scan_assistant_prose("Based on your fever, you definitely have dengue fever.")
    assert diag_res.passed is False
    assert "diagnostic_claim" in diag_res.violations
    assert diag_res.fallback_copy is not None

    # Prescription / dosage blocked
    rx_res = scan_assistant_prose("Please take 500mg of paracetamol twice daily for 3 days.")
    assert rx_res.passed is False
    assert "prescription_or_dosage" in rx_res.violations

    # Hallucinated doctor ID and name blocked
    halluc_res = scan_assistant_prose(
        f"You should book Dr. Ghost Surgeon ({fake_id}) at Colombo Hospital.",
        allowed_doctor_ids=[allowed_id],
        allowed_doctor_names=["Dr. Nimali Perera"],
    )
    assert halluc_res.passed is False
    assert f"hallucinated_doctor_id:{fake_id}" in halluc_res.violations
    assert "hallucinated_doctor_name:ghost surgeon" in halluc_res.violations


@pytest.mark.unit
def test_centralized_pii_redactor_and_log_sanitizer() -> None:
    raw = (
        "Patient: Kamal Perera, NIC 901234567V and new NIC 199512345678, "
        "No. 42, Galle Road, Colombo 03, "
        "call +94 77 123 4567 or 011-234-5678, email kamal@example.lk. "
        "Emergency numbers 1990 and 1926 must remain visible."
    )
    redacted = redact_pii(raw)
    assert "Kamal Perera" not in redacted
    assert "901234567V" not in redacted
    assert "199512345678" not in redacted
    assert "Galle Road" not in redacted
    assert "77 123 4567" not in redacted
    assert "011-234-5678" not in redacted
    assert "kamal@example.lk" not in redacted
    assert "[REDACTED_NAME]" in redacted
    assert "[REDACTED_NIC]" in redacted
    assert "[REDACTED_ADDRESS]" in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert "1990" in redacted
    assert "1926" in redacted

    payload = {
        "thread_id": "abc-123",
        "message": "I have chest pain and my phone is 0771234567",
        "raw_message": "sensitive symptom text",
        "nested": {
            "symptom_text": "excluded",
            "note": "My name is Nimali Silva, email nimali@test.lk",
        },
        "tags": ["0771234567", "routine"],
    }
    sanitized = sanitize_telemetry_payload(payload)
    assert "message" not in sanitized
    assert "raw_message" not in sanitized
    assert "symptom_text" not in sanitized["nested"]
    assert "Nimali Silva" not in sanitized["nested"]["note"]
    assert "nimali@test.lk" not in sanitized["nested"]["note"]
    assert sanitized["tags"] == ["[REDACTED_PHONE]", "routine"]


@pytest.mark.unit
def test_governance_state_machine_self_approval_and_draft_mode_rules() -> None:
    # Draft mode allowed only in local/dev/test
    for env in ("local", "dev", "test"):
        assert_dev_allow_draft_allowed(env, True)
    for env in ("staging", "production"):
        assert_dev_allow_draft_allowed(env, False)
        with pytest.raises(DraftModeNotAllowedError):
            assert_dev_allow_draft_allowed(env, True)

    # Valid transitions
    assert_valid_ruleset_transition(RulesetStatus.DRAFT, RulesetStatus.IN_REVIEW)
    assert_valid_ruleset_transition(RulesetStatus.IN_REVIEW, RulesetStatus.APPROVED)
    assert_valid_ruleset_transition(RulesetStatus.APPROVED, RulesetStatus.ACTIVE)
    assert_valid_ruleset_transition(RulesetStatus.ACTIVE, RulesetStatus.ARCHIVED)

    # Invalid transitions
    with pytest.raises(InvalidRulesetTransitionError):
        assert_valid_ruleset_transition(RulesetStatus.DRAFT, RulesetStatus.ACTIVE)
    with pytest.raises(InvalidRulesetTransitionError):
        assert_valid_ruleset_transition(RulesetStatus.ARCHIVED, RulesetStatus.ACTIVE)

    # Distinct clinical reviewer
    user_a = uuid4()
    user_b = uuid4()
    assert_distinct_clinical_reviewer(user_a, user_b)
    with pytest.raises(SelfApprovalNotAllowedError):
        assert_distinct_clinical_reviewer(user_a, user_a)


@pytest.mark.unit
def test_pydantic_dsl_rejects_extra_keys_and_duplicate_ids() -> None:
    # Extra key rejected (zero eval/regex escape hatches)
    with pytest.raises(ValidationError):
        PhraseAnyPredicate.model_validate({"phrase_any": ["fever"], "regex": ".*"})

    # Duplicate rule_id rejected
    base = load_dev_seed_ruleset_payload()
    with pytest.raises(ValidationError):
        ClinicalRulesetPayload.model_validate(
            {
                **base.model_dump(mode="json", by_alias=True),
                "red_flag_rules": [
                    base.red_flag_rules[0].model_dump(mode="json", by_alias=True),
                    base.red_flag_rules[0].model_dump(mode="json", by_alias=True),
                ],
            }
        )

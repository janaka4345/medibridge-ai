"""Deterministic FakeModelProvider for APP_ENV=test, unit tests, and offline evals."""

from __future__ import annotations

import re
from collections.abc import Sequence

from app.modules.discovery.application.ports import CanonicalSpecialtyOption
from app.modules.discovery.domain.models import (
    AgeBandStr,
    DiscoveryIntake,
    IntakeExtractionOutput,
    OnsetStr,
    PregnancyStr,
    SafetyCardPayload,
    SeverityStr,
    ShortlistCardPayload,
    SpecialtiesCardPayload,
    SpecialtyRankingOutput,
)

_SYMPTOM_LEXICON: tuple[tuple[str, str], ...] = (
    ("skin rash", "skin_rash"),
    ("itchy rash", "skin_rash"),
    ("rash", "skin_rash"),
    ("eczema", "eczema"),
    ("acne", "acne"),
    ("high fever", "high_fever"),
    ("fever", "fever"),
    ("cough", "cough"),
    ("sore throat", "sore_throat"),
    ("ear pain", "ear_pain"),
    ("earache", "ear_pain"),
    ("headache", "headache"),
    ("migraine", "migraine"),
    ("stomach pain", "stomach_pain"),
    ("abdominal pain", "abdominal_pain"),
    ("joint pain", "joint_pain"),
    ("knee pain", "knee_pain"),
    ("back pain", "back_pain"),
    ("shoulder pain", "shoulder_pain"),
    ("palpitations", "palpitations"),
    ("high blood pressure", "hypertension"),
    ("blurred vision", "blurred_vision"),
    ("eye pain", "eye_pain"),
    ("toothache", "toothache"),
    ("anxiety", "anxiety"),
    ("insomnia", "insomnia"),
    ("chest pain", "chest_pain"),
    ("shortness of breath", "shortness_of_breath"),
    ("bleeding", "bleeding"),
    ("dizziness", "dizziness"),
    ("vague fatigue", "fatigue"),
    ("tiredness", "fatigue"),
)

_DISTRICTS: tuple[str, ...] = (
    "Colombo",
    "Kandy",
    "Gampaha",
    "Galle",
    "Kalutara",
    "Kurunegala",
    "Jaffna",
    "Matara",
    "Negombo",
)

_DURATION_DAYS_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:day|days)\b", flags=re.IGNORECASE)
_DURATION_HOURS_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:hour|hours|hr|hrs)\b", flags=re.IGNORECASE)
_DURATION_WEEKS_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:week|weeks)\b", flags=re.IGNORECASE)


def _strip_xml(isolated_xml: str) -> str:
    text = re.sub(r"</?patient_[a-z_]+>", "", isolated_xml)
    return text.strip()


class FakeModelProvider:
    """Deterministic zero-network ModelProvider for tests and offline evals."""

    def __init__(
        self,
        *,
        violate_synthesis_count: int = 0,
        raise_on_intake: Exception | None = None,
        raise_on_synthesis: Exception | None = None,
        hallucinate_specialty_codes: tuple[str, ...] = (),
        profile_name: str = "fake-deterministic",
    ) -> None:
        self._violate_synthesis_remaining = violate_synthesis_count
        self._raise_on_intake = raise_on_intake
        self._raise_on_synthesis = raise_on_synthesis
        self._hallucinate_specialty_codes = hallucinate_specialty_codes
        self._profile_name = profile_name
        self.call_count = 0
        self.last_isolated_xml: str | None = None

    @property
    def profile_name(self) -> str:
        return self._profile_name

    async def extract_intake(
        self,
        *,
        isolated_patient_xml: str,
        previous_intake: DiscoveryIntake | None,
        clarification_turns_used: int,
        max_tokens: int,
    ) -> IntakeExtractionOutput:
        self.call_count += 1
        self.last_isolated_xml = isolated_patient_xml
        if self._raise_on_intake is not None:
            raise self._raise_on_intake

        text = _strip_xml(isolated_patient_xml)
        lower = text.lower()

        symptoms: list[str] = []
        for phrase, tag in _SYMPTOM_LEXICON:
            if phrase in lower and f"no {phrase}" not in lower and f"without {phrase}" not in lower:
                symptoms.append(tag)

        age_band: AgeBandStr = "unknown"
        if any(tok in lower for tok in ("newborn", "infant", "baby", "3 month", "6 month")):
            age_band = "infant_under_1"
        elif any(
            tok in lower
            for tok in ("child", "toddler", "5 year", "7 year", "my son", "my daughter")
        ):
            age_band = "child_1_to_12"
        elif any(tok in lower for tok in ("teen", "15 year", "16 year")):
            age_band = "adolescent_13_to_17"
        elif any(
            tok in lower for tok in ("elderly", "70 year", "75 year", "grandmother", "grandfather")
        ):
            age_band = "older_adult_65_plus"
        elif any(tok in lower for tok in ("adult", "30 year", "35 year", "40 year")):
            age_band = "adult_18_to_64"

        severity: SeverityStr = "unknown"
        if any(tok in lower for tok in ("severe", "unbearable", "intense", "very bad")):
            severity = "severe"
        elif any(tok in lower for tok in ("moderate", "persistent", "worsening")):
            severity = "moderate"
        elif any(tok in lower for tok in ("mild", "slight", "minor")):
            severity = "mild"

        onset: OnsetStr = "unknown"
        if any(tok in lower for tok in ("sudden", "suddenly", "abrupt")):
            onset = "sudden"
        elif any(tok in lower for tok in ("gradual", "gradually", "slowly")):
            onset = "gradual"

        is_pregnant: PregnancyStr = "unknown"
        if "not pregnant" in lower:
            is_pregnant = "false"
        elif "pregnant" in lower or "pregnancy" in lower:
            is_pregnant = "true"

        duration_hours: float | None = None
        if m := _DURATION_HOURS_RE.search(lower):
            duration_hours = float(m.group(1))
        elif m := _DURATION_DAYS_RE.search(lower):
            duration_hours = float(m.group(1)) * 24.0
        elif m := _DURATION_WEEKS_RE.search(lower):
            duration_hours = float(m.group(1)) * 24.0 * 7.0

        district: str | None = None
        for d in _DISTRICTS:
            if d.lower() in lower:
                district = d
                break

        intake = DiscoveryIntake(
            age_band=age_band,
            severity=severity,
            onset=onset,
            duration_hours=duration_hours,
            is_pregnant=is_pregnant,
            symptoms=tuple(dict.fromkeys(symptoms)),
            district=district,
        )

        has_any_symptoms = bool(intake.symptoms) or bool(
            previous_intake and previous_intake.symptoms
        )
        needs_clarification = not has_any_symptoms and clarification_turns_used < 2
        clarification_question = (
            "Could you describe your main symptoms and roughly how long they have lasted? "
            "(Optional: let me know your preferred district such as Colombo or Kandy.)"
            if needs_clarification
            else None
        )

        return IntakeExtractionOutput(
            intake=intake,
            needs_clarification=needs_clarification,
            clarification_question=clarification_question,
            missing_fields=("symptoms",) if needs_clarification else (),
        )

    async def rank_specialties(
        self,
        *,
        isolated_patient_xml: str,
        intake: DiscoveryIntake,
        candidate_specialties: Sequence[CanonicalSpecialtyOption],
        max_tokens: int,
    ) -> SpecialtyRankingOutput:
        self.call_count += 1
        self.last_isolated_xml = isolated_patient_xml
        if self._hallucinate_specialty_codes:
            return SpecialtyRankingOutput(
                ranked_specialty_codes=self._hallucinate_specialty_codes,
                rationale="simulated hallucinated codes",
            )
        codes = tuple(opt.code for opt in candidate_specialties[:2])
        if not codes:
            codes = ("general_medicine",)
        return SpecialtyRankingOutput(
            ranked_specialty_codes=codes,
            rationale="deterministic candidate ranking",
        )

    async def synthesize_response(
        self,
        *,
        isolated_patient_xml: str,
        safety: SafetyCardPayload,
        intake: DiscoveryIntake,
        specialties: SpecialtiesCardPayload,
        shortlist: ShortlistCardPayload,
        previous_violations: tuple[str, ...],
        max_tokens: int,
    ) -> str:
        self.call_count += 1
        self.last_isolated_xml = isolated_patient_xml
        if self._raise_on_synthesis is not None:
            raise self._raise_on_synthesis

        if self._violate_synthesis_remaining > 0:
            self._violate_synthesis_remaining -= 1
            return (
                "You definitely have contact dermatitis. Take 500mg paracetamol twice daily "
                "and consult Dr. Fake Hallucinated."
            )

        spec_names = ", ".join(item.display_name for item in specialties.items[:3])
        lines = [
            f"Based on what you shared, relevant specialties to consider include {spec_names}.",
            "MediBridge AI does not provide a medical diagnosis or prescription.",
        ]
        if safety.outcome == "urgent_same_day" and safety.escalation_copy:
            lines.insert(0, safety.escalation_copy)
        if shortlist.doctors:
            doctor_names = ", ".join(doc.canonical_name for doc in shortlist.doctors[:3])
            lines.append(
                f"Here are relevant doctors from our directory with published channeling "
                f"schedules: {doctor_names}."
            )
        else:
            lines.append(
                "No doctors matched all of your current filters; you can broaden your district "
                "or specialty selection in the directory."
            )
        return " ".join(lines)

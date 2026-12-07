from typing import Any


def _norm_opt_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def compute_doctor_diff(
    *,
    existing_canonical_name: str,
    existing_title: str | None,
    existing_qualifications_text: str | None,
    existing_photo_url: str | None,
    existing_slmc_number: str | None,
    existing_specialty_codes: tuple[str, ...],
    proposed_payload: dict[str, Any],
    resolved_specialty_codes: tuple[str, ...],
) -> dict[str, dict[str, Any]]:
    """Compute deterministic field diffs between an existing catalog doctor and a staged item."""
    diffs: dict[str, dict[str, Any]] = {}

    proposed_name = _norm_opt_str(proposed_payload.get("canonical_name"))
    if proposed_name and proposed_name != existing_canonical_name.strip():
        diffs["canonical_name"] = {"before": existing_canonical_name, "after": proposed_name}

    proposed_title = _norm_opt_str(proposed_payload.get("title"))
    if proposed_title is not None and proposed_title != _norm_opt_str(existing_title):
        diffs["title"] = {"before": existing_title, "after": proposed_title}

    proposed_qual = _norm_opt_str(proposed_payload.get("qualifications_raw"))
    if proposed_qual is not None and proposed_qual != _norm_opt_str(existing_qualifications_text):
        diffs["qualifications_text"] = {
            "before": existing_qualifications_text,
            "after": proposed_qual,
        }

    proposed_photo = _norm_opt_str(proposed_payload.get("photo_url"))
    if proposed_photo is not None and proposed_photo != _norm_opt_str(existing_photo_url):
        diffs["photo_url"] = {"before": existing_photo_url, "after": proposed_photo}

    proposed_slmc = _norm_opt_str(proposed_payload.get("slmc_number"))
    if proposed_slmc is not None and proposed_slmc != _norm_opt_str(existing_slmc_number):
        diffs["slmc_number"] = {"before": existing_slmc_number, "after": proposed_slmc}

    existing_specs = sorted({c.strip().lower() for c in existing_specialty_codes if c.strip()})
    proposed_specs = sorted({c.strip().lower() for c in resolved_specialty_codes if c.strip()})
    if proposed_specs and proposed_specs != existing_specs:
        diffs["specialty_codes"] = {"before": existing_specs, "after": proposed_specs}

    return diffs


def compute_hospital_diff(
    *,
    existing_name_en: str | None,
    existing_branch_name: str | None,
    existing_address: str | None,
    existing_city: str | None,
    existing_district: str | None,
    existing_phone: str | None,
    existing_website_url: str | None,
    existing_default_booking_url: str | None,
    proposed_payload: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Compute deterministic field diffs between an existing Hospital and a staged branch."""
    field_pairs: tuple[tuple[str, str | None, str], ...] = (
        ("hospital_name", existing_name_en, "hospital_name"),
        ("branch_name", existing_branch_name, "branch_name"),
        ("address", existing_address, "address"),
        ("city", existing_city, "city"),
        ("district", existing_district, "district"),
        ("phone", existing_phone, "phone"),
        ("website_url", existing_website_url, "website_url"),
        ("default_booking_url", existing_default_booking_url, "default_booking_url"),
    )
    diffs: dict[str, dict[str, Any]] = {}
    for diff_key, before_val, payload_key in field_pairs:
        proposed = _norm_opt_str(proposed_payload.get(payload_key))
        if proposed is not None and proposed != _norm_opt_str(before_val):
            diffs[diff_key] = {"before": before_val, "after": proposed}
    return diffs

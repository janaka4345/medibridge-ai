"""Loader for the version-controlled dev seed Clinical Ruleset JSON."""

import json
from pathlib import Path

from app.modules.safety.domain.models import ClinicalRulesetPayload

DEV_RULESET_SEED_PATH = Path(__file__).resolve().parent / "seeds" / "ruleset_v0_1_0_dev.json"


def load_dev_seed_ruleset_payload(path: Path | None = None) -> ClinicalRulesetPayload:
    """Load and strictly validate ruleset_v0_1_0_dev.json via Pydantic."""
    target = path or DEV_RULESET_SEED_PATH
    raw = json.loads(target.read_text(encoding="utf-8"))
    return ClinicalRulesetPayload.model_validate(raw)

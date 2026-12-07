import hashlib
import json
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StagedItemBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_code: str = Field(min_length=1, max_length=64)
    external_source_key: str = Field(min_length=1, max_length=255)
    source_url: str = Field(min_length=1)
    scraped_at: datetime
    raw_hash: str = Field(min_length=64, max_length=64)


class DoctorProfileItem(StagedItemBase):
    entity_type: Literal["doctor_profile"] = "doctor_profile"
    raw_name: str = Field(min_length=1)
    title: str | None = None
    canonical_name: str = Field(min_length=1)
    normalized_name: str = Field(min_length=1)
    qualifications_raw: str | None = None
    qualifications_list: list[str] = Field(default_factory=list)
    raw_specialty_labels: list[str] = Field(min_length=1)
    hospital_name: str | None = None
    branch_name: str | None = None
    photo_url: str | None = None
    booking_url: str | None = None
    slmc_number: str | None = None


class HospitalBranchItem(StagedItemBase):
    entity_type: Literal["hospital_branch"] = "hospital_branch"
    hospital_name: str = Field(min_length=1)
    branch_name: str = Field(min_length=1)
    address: str | None = None
    city: str | None = None
    district: str | None = None
    phone: str | None = None
    website_url: str | None = None
    default_booking_url: str | None = None
    centres_of_excellence: list[str] = Field(default_factory=list)


StagedItemPayload = Annotated[
    DoctorProfileItem | HospitalBranchItem,
    Field(discriminator="entity_type"),
]


def compute_raw_hash(payload: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 content hash excluding volatile timestamps/hashes."""
    stable = {k: v for k, v in payload.items() if k not in {"raw_hash", "scraped_at"}}
    encoded = json.dumps(stable, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()

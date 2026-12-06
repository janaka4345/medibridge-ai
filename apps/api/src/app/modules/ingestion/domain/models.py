from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class LegalClearanceStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REVOKED = "revoked"


class CrawlMode(StrEnum):
    FIXTURE = "fixture"
    LIVE = "live"


class StagedEntityType(StrEnum):
    DOCTOR_PROFILE = "doctor_profile"
    HOSPITAL_BRANCH = "hospital_branch"


class CrawlRunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    INGESTED = "ingested"
    RECONCILING = "reconciling"
    COMPLETED = "completed"
    FAILED = "failed"
    DRIFT_ABORTED = "drift_aborted"


class StagedItemIngestStatus(StrEnum):
    RAW_INGESTED = "raw_ingested"
    RECONCILED = "reconciled"
    SUPPRESSED_OPT_OUT = "suppressed_opt_out"
    UNCHANGED_HEARTBEAT = "unchanged_heartbeat"
    INVALID = "invalid"


class StagedChangeType(StrEnum):
    NEW = "new"
    UPDATE = "update"
    DUPLICATE_CANDIDATE = "duplicate_candidate"


class StagedChangeReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    MERGED = "merged"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class DataSource:
    id: UUID
    code: str
    name: str
    spider_name: str
    entity_type: StagedEntityType
    base_url: str
    legal_clearance_status: LegalClearanceStatus
    legal_clearance_notes: str | None
    is_enabled: bool
    robots_obey: bool
    crawl_delay_sec: float
    crawl_mode: CrawlMode
    crawl_config: dict[str, Any]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class CrawlRun:
    id: UUID
    source_id: UUID
    status: CrawlRunStatus
    crawl_mode: CrawlMode
    triggered_by_user_id: UUID | None
    celery_task_id: str | None
    items_scraped: int
    items_invalid: int
    items_skipped_non_doctor: int
    items_suppressed_opt_out: int
    items_unchanged_heartbeat: int
    staged_changes_created: int
    error_summary: str | None
    telemetry: dict[str, Any]
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class StagedItem:
    id: UUID
    crawl_run_id: UUID
    source_id: UUID
    entity_type: StagedEntityType
    external_source_key: str
    source_url: str
    raw_hash: str
    payload: dict[str, Any]
    ingest_status: StagedItemIngestStatus
    scraped_at: datetime
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DuplicateCandidate:
    doctor_id: UUID
    canonical_name: str
    similarity: float


@dataclass(frozen=True, slots=True)
class StagedChange:
    id: UUID
    crawl_run_id: UUID
    staged_item_id: UUID
    source_id: UUID
    entity_type: StagedEntityType
    external_source_key: str
    change_type: StagedChangeType
    matched_entity_id: UUID | None
    match_method: str | None
    duplicate_candidate_ids: tuple[UUID, ...]
    duplicate_candidates: tuple[DuplicateCandidate, ...]
    proposed_payload: dict[str, Any]
    diff_fields: dict[str, dict[str, Any]]
    resolved_specialty_codes: tuple[str, ...]
    unmapped_specialty_labels: tuple[str, ...]
    review_status: StagedChangeReviewStatus
    reviewed_by_user_id: UUID | None
    reviewed_at: datetime | None
    review_reason: str | None
    applied_entity_id: UUID | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ReconcileResult:
    crawl_run_id: UUID
    status: CrawlRunStatus
    items_processed: int
    items_suppressed_opt_out: int
    items_unchanged_heartbeat: int
    staged_changes_created: int
    unmapped_specialty_count: int = 0
    errors: tuple[str, ...] = field(default_factory=tuple)

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db.base import Base

INGESTION_SCHEMA = "ingestion"


class DataSourceORM(Base):
    __tablename__ = "data_sources"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_data_sources_entity_type_valid",
        ),
        CheckConstraint(
            "legal_clearance_status IN ('pending_review', 'approved', 'revoked')",
            name="ck_data_sources_legal_clearance_status_valid",
        ),
        CheckConstraint(
            "crawl_mode IN ('fixture', 'live')",
            name="ck_data_sources_crawl_mode_valid",
        ),
        CheckConstraint(
            "crawl_delay_sec >= 2.0",
            name="ck_data_sources_crawl_delay_min",
        ),
        Index("ix_data_sources_code", "code", unique=True),
        {"schema": INGESTION_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    spider_name: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    base_url: Mapped[str] = mapped_column(Text, nullable=False)
    legal_clearance_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="pending_review",
        server_default="pending_review",
    )
    legal_clearance_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    robots_obey: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    crawl_delay_sec: Mapped[float] = mapped_column(
        Float, nullable=False, default=2.0, server_default=text("2.0")
    )
    crawl_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="fixture", server_default="fixture"
    )
    crawl_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class CrawlRunORM(Base):
    __tablename__ = "crawl_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'ingested', 'reconciling', "
            "'completed', 'failed', 'drift_aborted')",
            name="ck_crawl_runs_status_valid",
        ),
        CheckConstraint(
            "crawl_mode IN ('fixture', 'live')",
            name="ck_crawl_runs_crawl_mode_valid",
        ),
        Index("ix_crawl_runs_source_id", "source_id"),
        Index("ix_crawl_runs_status", "status"),
        {"schema": INGESTION_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.data_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="queued", server_default="queued"
    )
    crawl_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="fixture", server_default="fixture"
    )
    triggered_by_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    items_scraped: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    items_invalid: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    items_skipped_non_doctor: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    items_suppressed_opt_out: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    items_unchanged_heartbeat: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    staged_changes_created: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    telemetry: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class StagedItemORM(Base):
    __tablename__ = "staged_items"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_staged_items_entity_type_valid",
        ),
        CheckConstraint(
            "ingest_status IN ('raw_ingested', 'reconciled', 'suppressed_opt_out', "
            "'unchanged_heartbeat', 'invalid')",
            name="ck_staged_items_ingest_status_valid",
        ),
        UniqueConstraint(
            "crawl_run_id",
            "entity_type",
            "external_source_key",
            name="uq_staged_items_run_entity_key",
        ),
        Index("ix_staged_items_crawl_run_id", "crawl_run_id"),
        Index("ix_staged_items_source_id", "source_id"),
        {"schema": INGESTION_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    crawl_run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.crawl_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.data_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_source_key: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    raw_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    ingest_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="raw_ingested", server_default="raw_ingested"
    )
    scraped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class StagedChangeORM(Base):
    __tablename__ = "staged_changes"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_staged_changes_entity_type_valid",
        ),
        CheckConstraint(
            "change_type IN ('new', 'update', 'duplicate_candidate')",
            name="ck_staged_changes_change_type_valid",
        ),
        CheckConstraint(
            "review_status IN ('pending', 'approved', 'merged', 'rejected')",
            name="ck_staged_changes_review_status_valid",
        ),
        UniqueConstraint("staged_item_id", name="uq_staged_changes_staged_item_id"),
        Index("ix_staged_changes_crawl_run_id", "crawl_run_id"),
        Index("ix_staged_changes_source_id", "source_id"),
        Index("ix_staged_changes_review_status", "review_status"),
        {"schema": INGESTION_SCHEMA},
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    crawl_run_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.crawl_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    staged_item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.staged_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{INGESTION_SCHEMA}.data_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_source_key: Mapped[str] = mapped_column(String(255), nullable=False)
    change_type: Mapped[str] = mapped_column(String(32), nullable=False)
    matched_entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    match_method: Mapped[str | None] = mapped_column(String(32), nullable=True)
    duplicate_candidates: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    proposed_payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    diff_fields: Mapped[dict[str, dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    resolved_specialty_codes: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    unmapped_specialty_labels: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default="pending"
    )
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    applied_entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

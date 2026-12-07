"""Add ingestion schema tables and least-privilege crawler_writer grants (Ticket 11, ADR-0004).

Revision ID: 0007_ingestion_tables
Revises: 0006_discovery_turns_saved
Create Date: 2026-12-06 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_ingestion_tables"
down_revision: str | Sequence[str] | None = "0006_discovery_turns_saved"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INGESTION_SCHEMA = "ingestion"


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {INGESTION_SCHEMA}")

    op.create_table(
        "data_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("spider_name", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=False),
        sa.Column(
            "legal_clearance_status",
            sa.String(length=32),
            server_default="pending_review",
            nullable=False,
        ),
        sa.Column("legal_clearance_notes", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("robots_obey", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("crawl_delay_sec", sa.Float(), server_default=sa.text("2.0"), nullable=False),
        sa.Column("crawl_mode", sa.String(length=16), server_default="fixture", nullable=False),
        sa.Column(
            "crawl_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_data_sources_entity_type_valid",
        ),
        sa.CheckConstraint(
            "legal_clearance_status IN ('pending_review', 'approved', 'revoked')",
            name="ck_data_sources_legal_clearance_status_valid",
        ),
        sa.CheckConstraint(
            "crawl_mode IN ('fixture', 'live')",
            name="ck_data_sources_crawl_mode_valid",
        ),
        sa.CheckConstraint(
            "crawl_delay_sec >= 2.0",
            name="ck_data_sources_crawl_delay_min",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        schema=INGESTION_SCHEMA,
    )
    op.create_index(
        "ix_data_sources_code",
        "data_sources",
        ["code"],
        unique=True,
        schema=INGESTION_SCHEMA,
    )

    op.create_table(
        "crawl_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="queued", nullable=False),
        sa.Column("crawl_mode", sa.String(length=16), server_default="fixture", nullable=False),
        sa.Column("triggered_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("celery_task_id", sa.String(length=128), nullable=True),
        sa.Column("items_scraped", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("items_invalid", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "items_skipped_non_doctor", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "items_suppressed_opt_out", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "items_unchanged_heartbeat", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column(
            "staged_changes_created", sa.Integer(), server_default=sa.text("0"), nullable=False
        ),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column(
            "telemetry",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'ingested', 'reconciling', "
            "'completed', 'failed', 'drift_aborted')",
            name="ck_crawl_runs_status_valid",
        ),
        sa.CheckConstraint(
            "crawl_mode IN ('fixture', 'live')",
            name="ck_crawl_runs_crawl_mode_valid",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            [f"{INGESTION_SCHEMA}.data_sources.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=INGESTION_SCHEMA,
    )
    op.create_index("ix_crawl_runs_source_id", "crawl_runs", ["source_id"], schema=INGESTION_SCHEMA)
    op.create_index("ix_crawl_runs_status", "crawl_runs", ["status"], schema=INGESTION_SCHEMA)

    op.create_table(
        "staged_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("crawl_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("external_source_key", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("raw_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "ingest_status", sa.String(length=32), server_default="raw_ingested", nullable=False
        ),
        sa.Column(
            "scraped_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_staged_items_entity_type_valid",
        ),
        sa.CheckConstraint(
            "ingest_status IN ('raw_ingested', 'reconciled', 'suppressed_opt_out', "
            "'unchanged_heartbeat', 'invalid')",
            name="ck_staged_items_ingest_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["crawl_run_id"],
            [f"{INGESTION_SCHEMA}.crawl_runs.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            [f"{INGESTION_SCHEMA}.data_sources.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "crawl_run_id",
            "entity_type",
            "external_source_key",
            name="uq_staged_items_run_entity_key",
        ),
        schema=INGESTION_SCHEMA,
    )
    op.create_index(
        "ix_staged_items_crawl_run_id", "staged_items", ["crawl_run_id"], schema=INGESTION_SCHEMA
    )
    op.create_index(
        "ix_staged_items_source_id", "staged_items", ["source_id"], schema=INGESTION_SCHEMA
    )

    op.create_table(
        "staged_changes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("crawl_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("staged_item_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("external_source_key", sa.String(length=255), nullable=False),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column("matched_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("match_method", sa.String(length=32), nullable=True),
        sa.Column(
            "duplicate_candidates",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("proposed_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "diff_fields",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "resolved_specialty_codes",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "unmapped_specialty_labels",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("review_status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_reason", sa.Text(), nullable=True),
        sa.Column("applied_entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "entity_type IN ('doctor_profile', 'hospital_branch')",
            name="ck_staged_changes_entity_type_valid",
        ),
        sa.CheckConstraint(
            "change_type IN ('new', 'update', 'duplicate_candidate')",
            name="ck_staged_changes_change_type_valid",
        ),
        sa.CheckConstraint(
            "review_status IN ('pending', 'approved', 'merged', 'rejected')",
            name="ck_staged_changes_review_status_valid",
        ),
        sa.ForeignKeyConstraint(
            ["crawl_run_id"],
            [f"{INGESTION_SCHEMA}.crawl_runs.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["staged_item_id"],
            [f"{INGESTION_SCHEMA}.staged_items.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            [f"{INGESTION_SCHEMA}.data_sources.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staged_item_id", name="uq_staged_changes_staged_item_id"),
        schema=INGESTION_SCHEMA,
    )
    op.create_index(
        "ix_staged_changes_crawl_run_id",
        "staged_changes",
        ["crawl_run_id"],
        schema=INGESTION_SCHEMA,
    )
    op.create_index(
        "ix_staged_changes_source_id",
        "staged_changes",
        ["source_id"],
        schema=INGESTION_SCHEMA,
    )
    op.create_index(
        "ix_staged_changes_review_status",
        "staged_changes",
        ["review_status"],
        schema=INGESTION_SCHEMA,
    )

    # Enforce least-privilege grants for crawler_writer (ADR-0004, ADR-0006):
    # - SELECT only on ingestion.data_sources
    # - SELECT, INSERT, UPDATE on ingestion.crawl_runs and ingestion.staged_items
    # - ZERO privileges on ingestion.staged_changes and all public.* tables
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crawler_writer') THEN
                GRANT USAGE ON SCHEMA ingestion TO crawler_writer;
                REVOKE ALL ON ALL TABLES IN SCHEMA ingestion FROM crawler_writer;
                GRANT SELECT ON TABLE ingestion.data_sources TO crawler_writer;
                GRANT SELECT, INSERT, UPDATE ON TABLE ingestion.crawl_runs TO crawler_writer;
                GRANT SELECT, INSERT, UPDATE ON TABLE ingestion.staged_items TO crawler_writer;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index(
        "ix_staged_changes_review_status", table_name="staged_changes", schema=INGESTION_SCHEMA
    )
    op.drop_index(
        "ix_staged_changes_source_id", table_name="staged_changes", schema=INGESTION_SCHEMA
    )
    op.drop_index(
        "ix_staged_changes_crawl_run_id", table_name="staged_changes", schema=INGESTION_SCHEMA
    )
    op.drop_table("staged_changes", schema=INGESTION_SCHEMA)

    op.drop_index("ix_staged_items_source_id", table_name="staged_items", schema=INGESTION_SCHEMA)
    op.drop_index(
        "ix_staged_items_crawl_run_id", table_name="staged_items", schema=INGESTION_SCHEMA
    )
    op.drop_table("staged_items", schema=INGESTION_SCHEMA)

    op.drop_index("ix_crawl_runs_status", table_name="crawl_runs", schema=INGESTION_SCHEMA)
    op.drop_index("ix_crawl_runs_source_id", table_name="crawl_runs", schema=INGESTION_SCHEMA)
    op.drop_table("crawl_runs", schema=INGESTION_SCHEMA)

    op.drop_index("ix_data_sources_code", table_name="data_sources", schema=INGESTION_SCHEMA)
    op.drop_table("data_sources", schema=INGESTION_SCHEMA)
